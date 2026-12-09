// Optional browser regression outside CI/npm test; no Playwright dependency is added here.
// From frontend/: node browser-tests/notification-panel.mjs
// Set RADAR_PLAYWRIGHT_MODULE to an absolute Playwright index.mjs if it is installed elsewhere.
// Optional: RADAR_CHROMIUM_PATH, RADAR_FRONTEND_ROOT (another frontend checkout),
// RADAR_NOTIFICATION_EVIDENCE_PATH. All API responses below are explicitly FICTITIOUS;
// no backend, Push permission, real service worker, or external network is used.

import assert from 'node:assert/strict'
import console from 'node:console'
import { existsSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { isAbsolute, join, resolve } from 'node:path'
import process from 'node:process'
import { setTimeout as sleep } from 'node:timers/promises'
import { URL, fileURLToPath, pathToFileURL } from 'node:url'

const frontend = resolve(
  process.env.RADAR_FRONTEND_ROOT || join(fileURLToPath(new URL('.', import.meta.url)), '..'),
)
const viteEntry = join(frontend, 'node_modules/vite/dist/node/index.js')
assert.ok(existsSync(viteEntry), 'Vite must be installed in RADAR_FRONTEND_ROOT/node_modules')
const evidencePath = resolve(
  process.env.RADAR_NOTIFICATION_EVIDENCE_PATH ||
    join(tmpdir(), `radar-notification-panel-${Date.now()}-${process.pid}.json`),
)

async function loadPlaywright() {
  const modulePath = process.env.RADAR_PLAYWRIGHT_MODULE
  if (modulePath) {
    assert.ok(isAbsolute(modulePath), 'RADAR_PLAYWRIGHT_MODULE must be an absolute index.mjs path')
    return import(pathToFileURL(modulePath).href)
  }
  try {
    return await import('playwright')
  } catch (error) {
    throw new Error('Install optional Playwright or set RADAR_PLAYWRIGHT_MODULE', {
      cause: error,
    })
  }
}

function deferred() {
  let resolve
  const promise = new Promise((finish) => {
    resolve = finish
  })
  return { promise, resolve }
}

async function waitForCall(calls, predicate) {
  for (let attempt = 0; attempt < 250; attempt++) {
    if (calls.some(predicate)) return
    await sleep(20)
  }
  assert.fail('Expected fictitious API request was not made')
}

const fixtureId = 'virtual:radar-notification-panel-regression'
const fixturePlugin = {
  name: 'radar-notification-panel-regression',
  resolveId(id) {
    if (id === fixtureId) return `\0${fixtureId}`
  },
  load(id) {
    if (id !== `\0${fixtureId}`) return
    return `
      import { createApp } from 'vue'
      import NotificationPanel from '/src/components/NotificationPanel.vue'
      import { setLanguage } from '/src/i18n/index.ts'
      import '/src/styles/base.css'
      import '/src/styles/flows.css'
      window.__setLanguage = setLanguage
      let app = null
      window.__mountPanel = () => {
        if (app) app.unmount()
        document.querySelector('#app').replaceChildren()
        app = createApp(NotificationPanel)
        app.mount('#app')
      }
      window.__unmountPanel = () => {
        app?.unmount()
        app = null
        document.querySelector('#app').replaceChildren()
      }
      window.__mountPanel()
    `
  },
  configureServer(server) {
    server.middlewares.use(async (req, res, next) => {
      if (req.url?.split('?')[0] !== '/__notification_fixture.html') return next()
      const html = `<!doctype html><html lang="es"><head><meta charset="utf-8"></head>
        <body><main id="app"></main><script type="module">import '${fixtureId}'</script></body></html>`
      try {
        res.setHeader('Content-Type', 'text/html; charset=utf-8')
        res.end(await server.transformIndexHtml(req.url, html))
      } catch (error) {
        next(error)
      }
    })
  },
}

const originalCwd = process.cwd()
const cacheDir = mkdtempSync(join(tmpdir(), 'radar-notification-vite-'))
const evidence = {
  fixture: 'REAL NotificationPanel.vue and notifications.ts; FICTITIOUS API doubles',
  scenarios: [],
}
let server
let browser

function saveEvidence() {
  writeFileSync(evidencePath, JSON.stringify(evidence, null, 2))
  console.log(`Notification panel evidence: ${evidencePath}`)
}

try {
  process.chdir(frontend)
  const { createServer } = await import(pathToFileURL(viteEntry).href)
  const playwright = await loadPlaywright()
  const chromium = playwright.chromium || playwright.default?.chromium
  assert.ok(chromium, 'Playwright module does not export chromium')
  server = await createServer({
    root: frontend,
    configFile: join(frontend, 'vite.config.ts'),
    cacheDir,
    plugins: [fixturePlugin],
    server: {
      host: '127.0.0.1',
      port: 0,
      strictPort: false,
      fs: { allow: [frontend, realpathSync(join(frontend, 'node_modules'))] },
    },
  })
  await server.listen()
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`
  browser = await chromium.launch({
    ...(process.env.RADAR_CHROMIUM_PATH ? { executablePath: process.env.RADAR_CHROMIUM_PATH } : {}),
  })
  const context = await browser.newContext({ viewport: { width: 800, height: 800 } })
  await context.addInitScript(() => {
    globalThis.window.__unsafeCalls = []
    globalThis.window.__fictionalSW = { calls: [], unsubscribeThrows: false }
    class FictionalNotification {
      static permission = 'default'
      static requestPermission() {
        globalThis.window.__unsafeCalls.push('Push permission')
        throw new Error('Push permission is forbidden in this fixture')
      }
    }
    globalThis.window.Notification = FictionalNotification
    globalThis.window.PushManager = class {}
    Object.defineProperty(globalThis.navigator, 'serviceWorker', {
      configurable: true,
      value: {
        register() {
          globalThis.window.__unsafeCalls.push('service worker register')
          throw new Error('Service workers are forbidden in this fixture')
        },
        async getRegistration(scope) {
          globalThis.window.__fictionalSW.calls.push(['getRegistration', scope])
          return {
            pushManager: {
              async getSubscription() {
                globalThis.window.__fictionalSW.calls.push(['getSubscription'])
                return {
                  async unsubscribe() {
                    globalThis.window.__fictionalSW.calls.push(['unsubscribe'])
                    if (globalThis.window.__fictionalSW.unsubscribeThrows)
                      throw new Error('FICTITIOUS unsubscribe failure')
                    return true
                  },
                }
              },
            },
          }
        },
      },
    })
  })
  const api = {
    calls: [],
    unsafe: [],
    authStatus: 200,
    initialAuth: deferred(),
    pendingDelete: null,
    pendingNotice: null,
    hasBookmark: true,
    hasDevice: true,
    deviceDeleteStatuses: [],
  }
  await context.route('**/*', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== origin) return route.abort()
    if (!url.pathname.startsWith('/api/v1/')) return route.continue()
    const path = url.pathname
    const method = request.method()
    api.calls.push({ path, method })
    const reply = (status, body) => route.fulfill({ status, json: body }).catch(() => undefined)
    if (path.endsWith('/auth/me/') && method === 'GET') {
      const status = api.initialAuth ? await api.initialAuth.promise : api.authStatus
      api.initialAuth = null
      return status === 200
        ? reply(200, {
            id: 'fictitious-user',
            username: 'ficticio',
            public_name: 'Persona ficticia',
          })
        : reply(status, { detail: 'Sesión o servicio ficticio no disponible' })
    }
    if (path.endsWith('/auth/csrf/') && method === 'GET')
      return reply(200, { csrfToken: 'fictitious-csrf' })
    if (path.endsWith('/bookmarks/event-fixture/') && method === 'DELETE') {
      if (api.pendingDelete) {
        const pending = api.pendingDelete
        api.pendingDelete = null
        await pending.promise
      }
      api.hasBookmark = false
      return route.fulfill({ status: 204, body: '' }).catch(() => undefined)
    }
    if (path.endsWith('/subscriptions/device-fixture/') && method === 'DELETE') {
      const status = api.deviceDeleteStatuses.shift()
      if (status === 204) {
        api.hasDevice = false
        return route.fulfill({ status: 204, body: '' }).catch(() => undefined)
      }
      if (status === 503) return reply(503, { detail: 'FICTITIOUS remote failure' })
    }
    if (path.endsWith('/bookmarks/') && method === 'GET')
      return reply(200, {
        count: api.hasBookmark ? 1 : 0,
        next: null,
        previous: null,
        results: api.hasBookmark
          ? [
              {
                event: {
                  id: 'event-fixture',
                  slug: 'evento-ficticio',
                  title: 'FICTICIO · Evento de prueba',
                },
                reminder_minutes: 60,
              },
            ]
          : [],
      })
    if (path.endsWith('/settings/') && method === 'GET')
      return reply(200, {
        enabled: false,
        available: false,
        public_key: '',
        privacy_version: 'fixture',
        language: 'es',
        default_minutes: 60,
      })
    if (path.endsWith('/subscriptions/') && method === 'GET')
      return reply(200, {
        count: api.hasDevice ? 1 : 0,
        next: null,
        previous: null,
        results: api.hasDevice
          ? [{ id: 'device-fixture', created_at: '2026-01-01T00:00:00Z' }]
          : [],
      })
    if (path.endsWith('/me/notifications/') && method === 'GET') {
      if (api.pendingNotice) {
        const pending = api.pendingNotice
        api.pendingNotice = null
        await pending.promise
      }
      return reply(200, {
        count: 1,
        next: null,
        previous: null,
        results: [
          {
            id: 'notice-fixture',
            title: 'FICTICIO · Aviso',
            body: 'Aviso de prueba',
            url: '/eventos/evento-ficticio/',
            created_at: '2026-01-01T00:00:00Z',
          },
        ],
      })
    }
    api.unsafe.push(`${method} ${path}`)
    return reply(403, { detail: 'Ruta o mutación no permitida en la fixture' })
  })
  const page = await context.newPage()
  const pageErrors = []
  page.on('pageerror', (error) => pageErrors.push(error.message))
  const panel = page.locator('.notification-panel')
  const record = async (name) => {
    evidence.scenarios.push({
      name,
      status: await panel
        .getByRole('status')
        .innerText()
        .catch(() => null),
      formBusy: (await panel.locator('form').count())
        ? await panel.locator('form').getAttribute('aria-busy')
        : null,
      text: await page.locator('#app').innerText(),
      calls: api.calls.length,
    })
    saveEvidence()
  }

  await page.goto(`${origin}/__notification_fixture.html`, { waitUntil: 'domcontentloaded' })
  await waitForCall(api.calls, ({ path }) => path.endsWith('/auth/me/'))
  await record('initial loading')
  assert.ok((await panel.getByRole('status').innerText()).includes('Cargando recordatorios'))
  assert.equal(await panel.locator('form').count(), 0)
  assert.equal(await panel.getByText('No hay dispositivos conectados.').count(), 0)
  assert.equal(
    await panel.getByText('El servicio push no está disponible temporalmente.').count(),
    0,
  )
  const refreshDuringLoad = panel.getByRole('button', { name: 'Actualizar avisos' })
  assert.equal(await refreshDuringLoad.getAttribute('aria-disabled'), 'true')
  assert.equal(await refreshDuringLoad.getAttribute('disabled'), null)
  await refreshDuringLoad.evaluate((button) => button.click())
  await sleep(50)
  assert.equal(api.calls.filter(({ path }) => path.endsWith('/auth/me/')).length, 1)

  api.initialAuth.resolve(503)
  await panel.getByRole('alert').waitFor({ timeout: 5000 })
  await record('initial 503 error')
  assert.equal(await panel.getByRole('button', { name: 'Reintentar' }).count(), 1)
  assert.equal(await panel.locator('form').count(), 0)

  await panel.getByRole('button', { name: 'Reintentar' }).click()
  await panel.getByRole('link', { name: 'FICTICIO · Evento de prueba' }).waitFor({ timeout: 5000 })
  await panel.getByRole('link', { name: /FICTICIO · Aviso/ }).waitFor({ timeout: 5000 })
  await record('retry ready')
  assert.equal(await panel.locator('form').getAttribute('aria-busy'), 'false')
  assert.equal(await panel.locator('form').count(), 1)
  assert.equal(await panel.getByRole('button', { name: 'Revocar' }).count(), 1)
  assert.equal(await panel.getByRole('alert').count(), 0)
  await page.waitForFunction(() =>
    globalThis.document.activeElement?.textContent?.includes('Actualizar avisos'),
  )

  const privateBeforeGuest = api.calls.filter(({ path }) => path.startsWith('/api/v1/me/')).length
  api.authStatus = 403
  await panel.getByRole('button', { name: 'Actualizar avisos' }).click()
  await panel.getByRole('link', { name: 'Mi cuenta' }).waitFor({ timeout: 5000 })
  await record('confirmed guest after ready')
  await page.waitForFunction(() =>
    globalThis.document.activeElement?.textContent?.includes('Mi cuenta'),
  )
  assert.equal(await panel.locator('form').count(), 0)
  assert.equal(await panel.getByRole('link', { name: 'FICTICIO · Evento de prueba' }).count(), 0)
  assert.equal(await panel.getByRole('link', { name: /FICTICIO · Aviso/ }).count(), 0)
  assert.equal(await panel.getByRole('button', { name: 'Actualizar avisos' }).count(), 0)
  assert.equal(
    api.calls.filter(({ path }) => path.startsWith('/api/v1/me/')).length,
    privateBeforeGuest,
  )

  api.authStatus = 200
  await page.evaluate(() => {
    globalThis.window.__unmountPanel()
    globalThis.window.__mountPanel()
  })
  await panel.getByRole('link', { name: 'FICTICIO · Evento de prueba' }).waitFor({ timeout: 5000 })
  const deleteHold = deferred()
  api.pendingDelete = deleteHold
  const removeButton = panel.getByRole('button', { name: 'Quitar' })
  await removeButton.click()
  await waitForCall(
    api.calls,
    ({ path, method }) => path.endsWith('/bookmarks/event-fixture/') && method === 'DELETE',
  )
  await record('DELETE pending')
  assert.equal(await removeButton.getAttribute('aria-disabled'), 'true')
  assert.equal(await removeButton.getAttribute('disabled'), null)
  assert.equal(await panel.locator('form').getAttribute('aria-busy'), 'true')
  await removeButton.evaluate((button) => button.click())
  await sleep(100)
  assert.equal(api.calls.filter(({ path }) => path.endsWith('/auth/csrf/')).length, 1)
  assert.equal(
    api.calls.filter(
      ({ path, method }) => path.endsWith('/bookmarks/event-fixture/') && method === 'DELETE',
    ).length,
    1,
  )
  deleteHold.resolve()
  await panel.getByRole('link', { name: 'FICTICIO · Evento de prueba' }).waitFor({
    state: 'detached',
    timeout: 5000,
  })
  await page.waitForFunction(() =>
    globalThis.document.activeElement?.textContent?.includes('Actualizar avisos'),
  )
  await record('DELETE completed once')

  const noticeHold = deferred()
  api.pendingNotice = noticeHold
  await panel.getByRole('button', { name: 'Actualizar avisos' }).click()
  await waitForCall(api.calls, ({ path }) => path.endsWith('/me/notifications/'))
  await record('refresh pending before unmount')
  await page.evaluate(() => globalThis.window.__unmountPanel())
  api.authStatus = 403
  await page.evaluate(() => globalThis.window.__mountPanel())
  noticeHold.resolve()
  await panel.getByRole('link', { name: 'Mi cuenta' }).waitFor({ timeout: 5000 })
  await record('late response after unmount; new guest panel')
  assert.equal(await panel.getByRole('link', { name: /FICTICIO · Aviso/ }).count(), 0)
  assert.equal(await panel.getByRole('link', { name: 'FICTICIO · Evento de prueba' }).count(), 0)

  api.authStatus = 200
  api.hasBookmark = true
  api.hasDevice = true
  api.deviceDeleteStatuses = [503, 204]
  await page.evaluate(() => {
    globalThis.localStorage.setItem('radar-push-device', 'device-fixture')
    globalThis.window.__unmountPanel()
    globalThis.window.__mountPanel()
  })
  await panel.getByRole('button', { name: 'Revocar' }).waitFor({ timeout: 5000 })
  await panel.getByRole('button', { name: 'Revocar' }).click()
  await page.waitForFunction(
    () =>
      Boolean(
        globalThis.document
          .querySelector('.notification-panel [role="status"]')
          ?.textContent?.trim(),
      ),
    null,
    { timeout: 5000 },
  )
  await record('current device DELETE 503 is not confirmed')
  assert.match(await panel.getByRole('status').innerText(), /Radar no confirmó la revocación/)
  assert.equal(await panel.getByRole('button', { name: 'Revocar' }).count(), 1)
  assert.equal(
    await page.evaluate(() => globalThis.localStorage.getItem('radar-push-device')),
    null,
  )
  assert.equal(
    api.calls.filter(
      ({ path, method }) => path.endsWith('/subscriptions/device-fixture/') && method === 'DELETE',
    ).length,
    1,
  )
  assert.ok(
    (await page.evaluate(() => globalThis.window.__fictionalSW.calls)).some(
      ([operation]) => operation === 'unsubscribe',
    ),
  )

  for (const [language, fragment] of [
    ['es', 'Radar no confirmó la revocación'],
    ['en', 'Radar did not confirm revocation'],
    ['fr', 'Radar n’a pas confirmé la révocation'],
    ['pt', 'Radar não confirmou a revogação'],
  ]) {
    await page.evaluate((value) => globalThis.window.__setLanguage(value), language)
    assert.ok((await panel.getByRole('status').innerText()).includes(fragment))
    assert.equal(await panel.getByRole('link', { name: 'FICTICIO · Evento de prueba' }).count(), 1)
    assert.equal(await panel.getByRole('link', { name: /FICTICIO · Aviso/ }).count(), 1)
  }
  await page.evaluate(() => globalThis.window.__setLanguage('es'))
  await record('no-confirmation message translated; API titles unchanged')

  await panel.getByRole('button', { name: 'Revocar' }).click()
  await panel.getByRole('button', { name: 'Revocar' }).waitFor({
    state: 'detached',
    timeout: 5000,
  })
  await page.waitForFunction(() =>
    globalThis.document
      .querySelector('.notification-panel [role="status"]')
      ?.textContent?.includes('Dispositivo revocado en Radar'),
  )
  await record('retry DELETE 204 removes the device row')
  assert.equal(
    api.calls.filter(
      ({ path, method }) => path.endsWith('/subscriptions/device-fixture/') && method === 'DELETE',
    ).length,
    2,
  )

  api.hasDevice = true
  api.deviceDeleteStatuses = [204]
  await page.evaluate(() => {
    globalThis.localStorage.setItem('radar-push-device', 'device-fixture')
    globalThis.window.__fictionalSW.unsubscribeThrows = true
    globalThis.window.__unmountPanel()
    globalThis.window.__mountPanel()
  })
  await panel.getByRole('button', { name: 'Revocar' }).waitFor({ timeout: 5000 })
  await panel.getByRole('button', { name: 'Revocar' }).click()
  await panel.getByRole('button', { name: 'Revocar' }).waitFor({
    state: 'detached',
    timeout: 5000,
  })
  await page.waitForFunction(() =>
    globalThis.document
      .querySelector('.notification-panel [role="status"]')
      ?.textContent?.includes('no pudo completar la limpieza del navegador'),
  )
  await record('DELETE 204 with unsubscribe failure warns about browser cleanup')
  assert.equal(
    await page.evaluate(() => globalThis.localStorage.getItem('radar-push-device')),
    null,
  )
  assert.equal(
    api.calls.filter(
      ({ path, method }) => path.endsWith('/subscriptions/device-fixture/') && method === 'DELETE',
    ).length,
    3,
  )
  assert.deepEqual(api.unsafe, [])
  assert.deepEqual(await page.evaluate(() => globalThis.window.__unsafeCalls), [])
  assert.deepEqual(pageErrors, [])
} catch (error) {
  evidence.failure = error instanceof Error ? error.message : String(error)
  saveEvidence()
  throw error
} finally {
  try {
    await browser?.close()
  } finally {
    await server?.close()
    rmSync(cacheDir, { recursive: true, force: true })
    process.chdir(originalCwd)
  }
}
