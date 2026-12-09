import { test } from 'node:test'
import assert from 'node:assert/strict'
import { register } from 'node:module'
import { setImmediate as nextTurn } from 'node:timers/promises'
import { URL } from 'node:url'

globalThis.window = { location: { hostname: 'localhost' } }
register('./ts-loader.mjs', import.meta.url)
const { initializeSaved, savedState, unsaveEvent } = await import('../src/api/notifications.ts')

const me = (id) => ({ id, username: id, email: `${id}@example.test` })
const settings = (default_minutes = 60) => ({ default_minutes })
const row = (id) => ({ event: { id }, reminder_minutes: 15 })
const page = (ids, next = null) => ({
  count: ids.length,
  next,
  previous: null,
  results: ids.map(row),
})

function json(status, body = {}) {
  return new globalThis.Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

const noContent = () => new globalThis.Response(null, { status: 204 })

function deferred() {
  let resolve
  let reject
  const promise = new Promise((yes, no) => {
    resolve = yes
    reject = no
  })
  return { promise, resolve, reject }
}

function mockFetch(handler) {
  const calls = []
  globalThis.fetch = (input, options) => {
    const path =
      new URL(input, 'http://localhost').pathname + new URL(input, 'http://localhost').search
    calls.push({ path, options })
    return handler(path, calls.length, options)
  }
  return calls
}

function resetState() {
  savedState.userId = ''
  savedState.defaultMinutes = 60
  savedState.ready = false
  savedState.events = {}
}

async function waitForCall(calls, fragment) {
  for (let attempt = 0; attempt < 50; attempt++) {
    if (calls.some(({ path }) => path.includes(fragment))) return
    await nextTurn()
  }
  assert.fail(`Expected a request containing ${fragment}`)
}

async function seedAccount(id = 'account-a', eventId = 'event-a') {
  mockFetch((path) => {
    if (path.endsWith('/auth/me/')) return json(200, me(id))
    if (path.endsWith('/notifications/settings/')) return json(200, settings(15))
    if (path.includes('/bookmarks/')) return json(200, page([eventId]))
    throw new Error(`Unexpected request: ${path}`)
  })
  await initializeSaved()
  assert.equal(savedState.userId, id)
  assert.deepEqual(Object.keys(savedState.events), [eventId])
}

test('401 and 403 are confirmed guest sessions; no private endpoints are requested', async () => {
  for (const status of [401, 403]) {
    resetState()
    const calls = mockFetch((path) => {
      assert.equal(path, '/api/v1/auth/me/')
      return json(status, { detail: 'No autorizado' })
    })
    await initializeSaved()
    assert.equal(savedState.ready, true)
    assert.equal(savedState.userId, '')
    assert.deepEqual(savedState.events, {})
    assert.equal(calls.length, 1)
  }
})

test('auth 503, 429 and network errors reject and allow a later successful retry', async () => {
  for (const failure of [503, 429, 'network']) {
    resetState()
    let fail = true
    const calls = mockFetch((path) => {
      if (path.endsWith('/auth/me/')) {
        if (fail)
          return failure === 'network' ? Promise.reject(new Error('offline')) : json(failure)
        return json(200, me('account-a'))
      }
      if (path.endsWith('/notifications/settings/')) return json(200, settings(30))
      if (path.includes('/bookmarks/')) return json(200, page(['event-a']))
      throw new Error(`Unexpected request: ${path}`)
    })
    await assert.rejects(initializeSaved(), (error) =>
      failure === 'network' ? error.status === 0 : error.status === failure,
    )
    assert.equal(savedState.ready, false)
    assert.equal(savedState.userId, '')
    assert.deepEqual(savedState.events, {})
    fail = false
    await initializeSaved()
    assert.equal(savedState.ready, true)
    assert.equal(savedState.userId, 'account-a')
    assert.deepEqual(Object.keys(savedState.events), ['event-a'])
    assert.equal(calls.filter(({ path }) => path.endsWith('/auth/me/')).length, 2)
  }
})

test('unknown identity after an auth outage clears the previous private snapshot', async () => {
  resetState()
  await seedAccount()
  mockFetch((path) => {
    assert.equal(path, '/api/v1/auth/me/')
    return Promise.reject(new Error('offline'))
  })
  await assert.rejects(initializeSaved(true), (error) => error.status === 0)
  assert.equal(savedState.ready, false)
  assert.equal(savedState.userId, '')
  assert.deepEqual(savedState.events, {})
})

test('confirmed 403 after logout clears a previously loaded account', async () => {
  resetState()
  await seedAccount()
  mockFetch((path) => {
    assert.equal(path, '/api/v1/auth/me/')
    return json(403, { detail: 'Sesión terminada' })
  })
  await initializeSaved(true)
  assert.equal(savedState.ready, true)
  assert.equal(savedState.userId, '')
  assert.deepEqual(savedState.events, {})
})

test('failure on bookmark page two never publishes page one or new settings', async () => {
  resetState()
  const secondPage = deferred()
  const calls = mockFetch((path) => {
    if (path.endsWith('/auth/me/')) return json(200, me('account-a'))
    if (path.endsWith('/notifications/settings/')) return json(200, settings(30))
    if (path.includes('page=1')) return json(200, page(['event-a'], 'next'))
    if (path.includes('page=2')) return secondPage.promise
    throw new Error(`Unexpected request: ${path}`)
  })
  const loading = initializeSaved()
  await waitForCall(calls, 'page=2')
  assert.equal(savedState.ready, false)
  assert.deepEqual(savedState.events, {})
  assert.equal(savedState.defaultMinutes, 60)
  secondPage.resolve(json(503))
  await assert.rejects(loading, (error) => error.status === 503)
  assert.equal(savedState.ready, false)
  assert.deepEqual(savedState.events, {})
  assert.equal(savedState.defaultMinutes, 60)
})

test('same-account refresh failure preserves the previous complete snapshot', async () => {
  resetState()
  await seedAccount()
  mockFetch((path) => {
    if (path.endsWith('/auth/me/')) return json(200, me('account-a'))
    if (path.endsWith('/notifications/settings/')) return json(200, settings(1440))
    if (path.includes('page=1')) return json(200, page(['new-event'], 'next'))
    if (path.includes('page=2')) return json(429)
    throw new Error(`Unexpected request: ${path}`)
  })
  await assert.rejects(initializeSaved(true), (error) => error.status === 429)
  assert.equal(savedState.ready, true)
  assert.equal(savedState.userId, 'account-a')
  assert.equal(savedState.defaultMinutes, 15)
  assert.deepEqual(Object.keys(savedState.events), ['event-a'])
})

test('confirmed identity change removes old private data before the new load finishes', async () => {
  resetState()
  await seedAccount()
  const firstPage = deferred()
  const calls = mockFetch((path) => {
    if (path.endsWith('/auth/me/')) return json(200, me('account-b'))
    if (path.endsWith('/notifications/settings/')) return json(200, settings(30))
    if (path.includes('page=1')) return firstPage.promise
    throw new Error(`Unexpected request: ${path}`)
  })
  const loading = initializeSaved(true)
  await waitForCall(calls, 'page=1')
  assert.equal(savedState.ready, false)
  assert.deepEqual(savedState.events, {})
  firstPage.resolve(json(200, page(['event-b'])))
  await loading
  assert.equal(savedState.ready, true)
  assert.equal(savedState.userId, 'account-b')
  assert.deepEqual(Object.keys(savedState.events), ['event-b'])
})

test('failed load for a different confirmed identity cannot restore prior private data', async () => {
  resetState()
  await seedAccount()
  mockFetch((path) => {
    if (path.endsWith('/auth/me/')) return json(200, me('account-b'))
    if (path.endsWith('/notifications/settings/')) return json(503)
    throw new Error(`Unexpected request: ${path}`)
  })
  await assert.rejects(initializeSaved(true), (error) => error.status === 503)
  assert.equal(savedState.ready, false)
  assert.equal(savedState.userId, '')
  assert.deepEqual(savedState.events, {})
})

test('concurrent initial calls share one request sequence', async () => {
  resetState()
  const auth = deferred()
  const calls = mockFetch((path) => {
    if (path.endsWith('/auth/me/')) return auth.promise
    if (path.endsWith('/notifications/settings/')) return json(200, settings())
    if (path.includes('/bookmarks/')) return json(200, page(['event-a']))
    throw new Error(`Unexpected request: ${path}`)
  })
  const first = initializeSaved()
  const second = initializeSaved()
  assert.strictEqual(second, first)
  assert.equal(calls.filter(({ path }) => path.endsWith('/auth/me/')).length, 1)
  auth.resolve(json(200, me('account-a')))
  await Promise.all([first, second])
  assert.deepEqual(Object.keys(savedState.events), ['event-a'])
})

test('older forced load cannot replace a newer completed identity', async () => {
  resetState()
  const oldPage = deferred()
  let authCalls = 0
  let pageCalls = 0
  const calls = mockFetch((path) => {
    if (path.endsWith('/auth/me/')) {
      authCalls++
      return json(200, me(authCalls === 1 ? 'account-a' : 'account-b'))
    }
    if (path.endsWith('/notifications/settings/')) return json(200, settings())
    if (path.includes('page=1')) {
      pageCalls++
      return pageCalls === 1 ? oldPage.promise : json(200, page(['event-b']))
    }
    throw new Error(`Unexpected request: ${path}`)
  })
  const older = initializeSaved()
  await waitForCall(calls, 'page=1')
  const newer = initializeSaved(true)
  await newer
  oldPage.resolve(json(200, page(['event-a'])))
  await older
  assert.equal(savedState.userId, 'account-b')
  assert.deepEqual(Object.keys(savedState.events), ['event-b'])
})

test('late auth error from an older load cannot clear a newer account', async () => {
  resetState()
  const oldAuth = deferred()
  let authCalls = 0
  mockFetch((path) => {
    if (path.endsWith('/auth/me/')) {
      authCalls++
      return authCalls === 1 ? oldAuth.promise : json(200, me('account-b'))
    }
    if (path.endsWith('/notifications/settings/')) return json(200, settings())
    if (path.includes('/bookmarks/')) return json(200, page(['event-b']))
    throw new Error(`Unexpected request: ${path}`)
  })
  const older = initializeSaved()
  await initializeSaved(true)
  oldAuth.reject(new Error('offline'))
  await assert.rejects(older, (error) => error.status === 0)
  assert.equal(savedState.ready, true)
  assert.equal(savedState.userId, 'account-b')
  assert.deepEqual(Object.keys(savedState.events), ['event-b'])
})

test('successful DELETE during a pending bookmark page cannot resurrect that saved event', async () => {
  resetState()
  await seedAccount()
  const pendingPage = deferred()
  let bookmarkCalls = 0
  const calls = mockFetch((path, _, options) => {
    if (path.endsWith('/auth/me/')) return json(200, me('account-a'))
    if (path.endsWith('/notifications/settings/')) return json(200, settings(15))
    if (path.endsWith('/auth/csrf/')) return json(200, { csrfToken: 'fixture-csrf' })
    if (path.endsWith('/bookmarks/event-a/')) {
      assert.equal(options.method, 'DELETE')
      return noContent()
    }
    if (path.includes('page=1')) {
      bookmarkCalls++
      return bookmarkCalls === 1 ? pendingPage.promise : json(200, page([]))
    }
    throw new Error(`Unexpected request: ${path}`)
  })
  const loading = initializeSaved(true)
  await waitForCall(calls, 'page=1')
  await unsaveEvent('event-a')
  assert.deepEqual(savedState.events, {})
  pendingPage.resolve(json(200, page(['event-a'])))
  await loading
  assert.deepEqual(savedState.events, {})
  assert.equal(bookmarkCalls, 2)
  assert.equal(calls.filter(({ path }) => path.endsWith('/bookmarks/event-a/')).length, 1)
})

test('successful DELETE while page two is pending discards the entire stale snapshot', async () => {
  resetState()
  await seedAccount()
  const pendingPageTwo = deferred()
  let firstPageCalls = 0
  const calls = mockFetch((path, _, options) => {
    if (path.endsWith('/auth/me/')) return json(200, me('account-a'))
    if (path.endsWith('/notifications/settings/')) return json(200, settings(15))
    if (path.endsWith('/auth/csrf/')) return json(200, { csrfToken: 'fixture-csrf' })
    if (path.endsWith('/bookmarks/event-a/')) {
      assert.equal(options.method, 'DELETE')
      return noContent()
    }
    if (path.includes('page=1')) {
      firstPageCalls++
      return json(200, firstPageCalls === 1 ? page(['event-a'], 'next') : page(['event-b']))
    }
    if (path.includes('page=2')) return pendingPageTwo.promise
    throw new Error(`Unexpected request: ${path}`)
  })
  const loading = initializeSaved(true)
  await waitForCall(calls, 'page=2')
  await unsaveEvent('event-a')
  assert.deepEqual(savedState.events, {})
  pendingPageTwo.resolve(json(200, page(['event-b'])))
  await loading
  assert.deepEqual(Object.keys(savedState.events), ['event-b'])
  assert.equal(firstPageCalls, 2)
})

test('failed DELETE preserves the cache and does not invalidate a pending refresh', async () => {
  resetState()
  await seedAccount()
  const pendingPage = deferred()
  let bookmarkCalls = 0
  const calls = mockFetch((path, _, options) => {
    if (path.endsWith('/auth/me/')) return json(200, me('account-a'))
    if (path.endsWith('/notifications/settings/')) return json(200, settings(15))
    if (path.endsWith('/auth/csrf/')) return json(200, { csrfToken: 'fixture-csrf' })
    if (path.endsWith('/bookmarks/event-a/')) {
      assert.equal(options.method, 'DELETE')
      return json(503, { detail: 'Unavailable' })
    }
    if (path.includes('page=1')) {
      bookmarkCalls++
      return pendingPage.promise
    }
    throw new Error(`Unexpected request: ${path}`)
  })
  const loading = initializeSaved(true)
  await waitForCall(calls, 'page=1')
  await assert.rejects(unsaveEvent('event-a'), (error) => error.status === 503)
  assert.deepEqual(Object.keys(savedState.events), ['event-a'])
  pendingPage.resolve(json(200, page(['event-a', 'event-b'])))
  await loading
  assert.deepEqual(Object.keys(savedState.events), ['event-a', 'event-b'])
  assert.equal(bookmarkCalls, 1)
})
