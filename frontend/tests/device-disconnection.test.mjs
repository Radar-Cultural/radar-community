import assert from 'node:assert/strict'
import { register } from 'node:module'
import { test } from 'node:test'
import { URL } from 'node:url'

globalThis.window = { location: { hostname: 'localhost' } }
register('./ts-loader.mjs', import.meta.url)
const { disconnectThisDevice } = await import('../src/api/notifications.ts')

const json = (status, body = {}) =>
  new globalThis.Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })

function fixture({
  id = 'device-fixture',
  csrfStatus = 200,
  deleteStatus = 204,
  deleteNetworkError = false,
  noServiceWorker = false,
  registrationNull = false,
  subscriptionNull = false,
  registrationError = false,
  unsubscribeError = false,
  unsubscribeResult = true,
  getItemError = false,
  removeItemError = false,
} = {}) {
  const calls = []
  const local = []
  let storedId = id
  const navigatorValue = {}
  if (!noServiceWorker)
    navigatorValue.serviceWorker = {
      async getRegistration(scope) {
        local.push(['getRegistration', scope])
        if (registrationError) throw new Error('FICTITIOUS registration failure')
        if (registrationNull) return null
        return {
          pushManager: {
            async getSubscription() {
              local.push(['getSubscription'])
              const subscriptionId = storedId
              if (subscriptionNull) return null
              return {
                async unsubscribe() {
                  local.push(['unsubscribe', subscriptionId])
                  if (unsubscribeError) throw new Error('FICTITIOUS unsubscribe failure')
                  return unsubscribeResult
                },
              }
            },
          },
        }
      },
    }
  Object.defineProperty(globalThis, 'navigator', {
    configurable: true,
    value: navigatorValue,
  })
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    value: {
      getItem(key) {
        local.push(['getItem', key])
        if (getItemError) throw new Error('FICTITIOUS storage read failure')
        return storedId
      },
      removeItem(key) {
        local.push(['removeItem', key])
        if (removeItemError) throw new Error('FICTITIOUS storage write failure')
        storedId = null
      },
    },
  })
  globalThis.fetch = async (input, options = {}) => {
    const path = new URL(input, 'http://localhost').pathname
    const method = options.method || 'GET'
    calls.push({ path, method, options })
    if (path === '/api/v1/auth/csrf/' && method === 'GET')
      return csrfStatus === 200
        ? json(200, { csrfToken: 'fixture-csrf' })
        : json(csrfStatus, { detail: 'FICTITIOUS CSRF failure' })
    if (path === '/api/v1/me/notifications/subscriptions/device-fixture/' && method === 'DELETE') {
      if (deleteNetworkError) throw new Error('FICTITIOUS network failure')
      return deleteStatus === 204
        ? new globalThis.Response(null, { status: 204 })
        : json(deleteStatus, { detail: 'FICTITIOUS server failure' })
    }
    throw new Error(`Unexpected network request: ${method} ${path}`)
  }
  return {
    calls,
    local,
    get storedId() {
      return storedId
    },
    set storedId(value) {
      storedId = value
    },
  }
}

test('DELETE 204 confirms server revocation and clears the local subscription', async () => {
  const effects = fixture()
  const result = await disconnectThisDevice()
  assert.deepEqual(result, { serverRevoked: true, localCleared: true })
  assert.deepEqual(
    effects.calls.map(({ path, method }) => [method, path]),
    [
      ['GET', '/api/v1/auth/csrf/'],
      ['DELETE', '/api/v1/me/notifications/subscriptions/device-fixture/'],
    ],
  )
  const deletion = effects.calls[1]
  assert.equal(deletion.options.credentials, 'same-origin')
  assert.equal(deletion.options.headers['X-CSRFToken'], 'fixture-csrf')
  assert.equal(deletion.options.headers['Content-Type'], 'application/json')
  assert.equal(effects.local.filter(([name]) => name === 'unsubscribe').length, 1)
  assert.equal(effects.storedId, null)
})

test('DELETE 503 is not reported as server success while local cleanup continues', async () => {
  const effects = fixture({ deleteStatus: 503 })
  const result = await disconnectThisDevice()
  assert.deepEqual(result, { serverRevoked: false, localCleared: true })
  assert.equal(effects.calls.filter(({ method }) => method === 'DELETE').length, 1)
  assert.equal(effects.local.filter(([name]) => name === 'unsubscribe').length, 1)
  assert.equal(effects.storedId, null)
})

test('DELETE 404 or network failure never confirms remote revocation', async () => {
  for (const failure of [{ deleteStatus: 404 }, { deleteNetworkError: true }]) {
    const effects = fixture(failure)
    const result = await disconnectThisDevice()
    assert.deepEqual(result, { serverRevoked: false, localCleared: true })
    assert.equal(effects.calls.filter(({ method }) => method === 'DELETE').length, 1)
    assert.equal(effects.local.filter(([name]) => name === 'unsubscribe').length, 1)
    assert.equal(effects.storedId, null)
  }
})

test('CSRF 404 prevents DELETE and cannot be mistaken for confirmed revocation', async () => {
  const effects = fixture({ csrfStatus: 404 })
  const result = await disconnectThisDevice()
  assert.deepEqual(result, { serverRevoked: false, localCleared: true })
  assert.deepEqual(
    effects.calls.map(({ method }) => method),
    ['GET'],
  )
  assert.equal(effects.storedId, null)
})

test('missing local device id cannot claim remote success or issue a DELETE', async () => {
  const effects = fixture({ id: null })
  const result = await disconnectThisDevice()
  assert.deepEqual(result, { serverRevoked: false, localCleared: true })
  assert.equal(effects.calls.length, 0)
  assert.equal(effects.local.filter(([name]) => name === 'unsubscribe').length, 1)
})

test('browser without service worker, registration or subscription still clears local storage', async () => {
  for (const absence of [
    { noServiceWorker: true },
    { registrationNull: true },
    { subscriptionNull: true },
  ]) {
    const effects = fixture(absence)
    const result = await disconnectThisDevice()
    assert.deepEqual(result, { serverRevoked: true, localCleared: true })
    assert.equal(effects.local.filter(([name]) => name === 'unsubscribe').length, 0)
    assert.equal(effects.storedId, null)
  }
})

test('registration, unsubscribe and storage failures do not reject logout cleanup', async () => {
  for (const failure of [
    { registrationError: true },
    { unsubscribeError: true },
    { removeItemError: true },
    { getItemError: true },
  ]) {
    const effects = fixture(failure)
    const result = await disconnectThisDevice()
    assert.equal(typeof result.serverRevoked, 'boolean')
    assert.equal(typeof result.localCleared, 'boolean')
    assert.ok(effects.local.some(([name]) => name === 'removeItem'))
    if (failure.getItemError) {
      assert.equal(result.serverRevoked, false)
      assert.equal(result.localCleared, true)
      assert.equal(effects.calls.length, 0)
      assert.ok(effects.local.some(([name]) => name === 'unsubscribe'))
    } else {
      assert.equal(result.serverRevoked, true)
      assert.equal(result.localCleared, false)
    }
  }
})

test('unsubscribe false means already inactive and still counts as local cleanup', async () => {
  const effects = fixture({ unsubscribeResult: false })
  const result = await disconnectThisDevice()
  assert.deepEqual(result, { serverRevoked: true, localCleared: true })
  assert.equal(effects.storedId, null)
})

test('a delayed revocation must not disconnect or erase a newly connected device', async () => {
  const effects = fixture()
  const fetch = globalThis.fetch
  let release
  const gate = new Promise((resolve) => {
    release = resolve
  })
  globalThis.fetch = async (input, options) => {
    const response = await fetch(input, options)
    if (options?.method === 'DELETE') await gate
    return response
  }
  const pending = disconnectThisDevice()
  for (let turn = 0; turn < 100; turn++) {
    if (effects.calls.some(({ method }) => method === 'DELETE')) break
    await new Promise((resolve) => globalThis.setTimeout(resolve, 0))
  }
  assert.ok(effects.calls.some(({ method }) => method === 'DELETE'))
  effects.storedId = 'new-device-fixture'
  release()
  const result = await pending
  assert.equal(result.serverRevoked, true)
  assert.equal(result.localCleared, false)
  assert.equal(effects.storedId, 'new-device-fixture')
  assert.ok(
    !effects.local.some(([name, id]) => name === 'unsubscribe' && id === 'new-device-fixture'),
  )
})

test('explicit selected device never revokes or clears a different tracked connection', async () => {
  const effects = fixture({ id: 'new-device-fixture' })
  const result = await disconnectThisDevice('device-fixture')
  assert.deepEqual(result, { serverRevoked: true, localCleared: false })
  assert.equal(effects.storedId, 'new-device-fixture')
  assert.equal(effects.calls.filter(({ method }) => method === 'DELETE').length, 1)
  assert.equal(effects.local.filter(([name]) => name === 'unsubscribe').length, 0)
  assert.equal(effects.local.filter(([name]) => name === 'removeItem').length, 0)
})
