import assert from 'node:assert/strict'
import console from 'node:console'
import { randomBytes } from 'node:crypto'
import { existsSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { isAbsolute, join, resolve } from 'node:path'
import process from 'node:process'
import { setTimeout as sleep } from 'node:timers/promises'
import { fileURLToPath, pathToFileURL, URL } from 'node:url'

// Optional browser regression, outside CI. Uses the real Vue panel and API client
// against FICTITIOUS responses only. No DNS, backend, credentials or external network.
// From frontend/: node browser-tests/site-connection-state.mjs
// Optional: RADAR_PLAYWRIGHT_MODULE=/absolute/path/to/playwright/index.mjs,
// RADAR_CHROMIUM_PATH=/absolute/path/to/chrome, RADAR_FRONTEND_ROOT=/baseline/frontend.
const frontend = resolve(
  process.env.RADAR_FRONTEND_ROOT || join(fileURLToPath(new URL('.', import.meta.url)), '..'),
)
assert.ok(existsSync(join(frontend, 'node_modules/vite/dist/node/index.js')))
const cacheDir = mkdtempSync(join(tmpdir(), 'radar-site-audit-'))
const evidencePath = resolve(
  process.env.RADAR_SITE_EVIDENCE_PATH || join(tmpdir(), `radar-site-state-${process.pid}.json`),
)
const token = `FICTICIO-${randomBytes(20).toString('hex')}`
const evidence = { fixture: 'REAL SiteConnectionPanel.vue; API FICTICIA', scenarios: [] }
const page = (results) => ({ count: results.length, next: null, previous: null, results })
const membership = (slug) => ({
  id: `member-${slug}`,
  user_id: 'self',
  public_name: 'FICTICIA · Persona',
  role: 'admin',
  active: true,
  organization: {
    id: slug,
    slug,
    name: `Organización ${slug.toUpperCase()} FICTICIA`,
    verified: true,
  },
})
const credential = {
  id: 'credential-a',
  prefix: 'FICTIC',
  scopes: ['events:sync'],
  created_at: '2026-01-01T00:00:00Z',
  expires_at: '2027-01-01T00:00:00Z',
  revoked_at: null,
}
const site = {
  id: 'site-a',
  name: 'Sitio A FICTICIO',
  domain: 'example.test',
  status: 'active',
  enabled: true,
  verified_at: '2026-01-01T00:00:00Z',
  revoked_at: null,
  last_exchange_at: null,
  last_result: null,
  dns_record: { type: 'TXT', name: '_radar.example.test', value: 'FICTICIO-DNS' },
  credentials: [credential],
}
let server, browser
let finishRotate
const rotateResponse = new Promise((resolve) => {
  finishRotate = resolve
})
const requests = []
let phase = 'rotate-denied',
  currentUser = 'self',
  revoked = false,
  issued = false,
  finishDetail,
  finishGroupPage
const heldDetail = new Promise((resolve) => {
  finishDetail = resolve
})
const heldGroupPage = new Promise((resolve) => {
  finishGroupPage = resolve
})
const fixtureId = 'virtual:radar-site-audit'
const plugin = {
  name: 'radar-site-audit',
  resolveId(id) {
    if (id === fixtureId) return `\0${fixtureId}`
  },
  load(id) {
    if (id !== `\0${fixtureId}`) return
    return `import { createApp, h, reactive } from 'vue'
      import SiteConnectionPanel from '/src/components/SiteConnectionPanel.vue'
      import { setLanguage, t } from '/src/i18n/index.ts'
      import '/src/styles/base.css'
      import '/src/styles/flows.css'
      const props = reactive({ enabled: true, userId: 'self' })
      window.__siteSetEnabled = value => { props.enabled = value }
      window.__siteSetUser = value => { props.userId = value }
      window.__siteSetLanguage = setLanguage
      window.__siteTranslate = t
      createApp({ render: () => h(SiteConnectionPanel, props) }).mount('#app')`
  },
  configureServer(vite) {
    vite.middlewares.use(async (req, res, next) => {
      if (req.url?.split('?')[0] !== '/__site_audit.html') return next()
      const html = `<!doctype html><html lang="es"><body><main id="app"></main><script type="module">import '${fixtureId}'</script></body></html>`
      res.setHeader('Content-Type', 'text/html; charset=utf-8')
      res.end(await vite.transformIndexHtml(req.url, html))
    })
  },
}
function save() {
  writeFileSync(evidencePath, JSON.stringify(evidence, null, 2))
}
try {
  process.chdir(frontend)
  const { createServer } = await import(
    pathToFileURL(join(frontend, 'node_modules/vite/dist/node/index.js')).href
  )
  const playwrightPath = process.env.RADAR_PLAYWRIGHT_MODULE
  if (playwrightPath)
    assert.ok(isAbsolute(playwrightPath), 'Playwright module path must be absolute')
  const playwright = playwrightPath
    ? await import(pathToFileURL(playwrightPath).href)
    : await import('playwright')
  const chromium = playwright.chromium || playwright.default?.chromium
  server = await createServer({
    root: frontend,
    configFile: join(frontend, 'vite.config.ts'),
    cacheDir,
    plugins: [plugin],
    server: {
      host: '127.0.0.1',
      port: 0,
      fs: { allow: [frontend, realpathSync(join(frontend, 'node_modules'))] },
    },
  })
  await server.listen()
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`
  browser = await chromium.launch(
    process.env.RADAR_CHROMIUM_PATH ? { executablePath: process.env.RADAR_CHROMIUM_PATH } : {},
  )
  const context = await browser.newContext()
  await context.route('**/*', async (route) => {
    const url = new URL(route.request().url())
    if (url.origin !== origin) return route.abort()
    if (!url.pathname.startsWith('/api/v1/')) return route.continue()
    const path = url.pathname,
      method = route.request().method()
    requests.push(`${method} ${path}`)
    const respond = (status, json) => route.fulfill({ status, json })
    if (path.endsWith('/auth/csrf/')) return respond(200, { csrfToken: 'FICTICIO-CSRF' })
    if (path.endsWith('/me/organizations/')) {
      if (phase === 'group-pagination' && url.searchParams.get('page') === '2') {
        await heldGroupPage
        return respond(503, { detail: 'FICTICIO página vieja no disponible' })
      }
      if (phase === 'group-pagination')
        return respond(200, {
          ...page([membership('a'), membership('b')]),
          next: 'FICTICIA-página-2',
        })
      return respond(200, page([membership(currentUser === 'self' ? 'a' : 'b')]))
    }
    if (path.endsWith('/me/organizations/a/integrations/') && method === 'GET')
      return respond(200, page([site]))
    if (path.endsWith('/me/organizations/b/integrations/') && method === 'GET')
      return respond(200, page([]))
    if (path.endsWith('/me/organizations/a/integrations/site-a/') && method === 'GET') {
      if (phase === 'user-switch') await heldDetail
      const deny = phase === 'rotate-denied' && requests.some((item) => item.includes('/rotate/'))
      const unavailable = phase === 'issue-recoverable' && issued
      return respond(
        deny ? 403 : unavailable ? 503 : 200,
        deny
          ? { detail: 'FICTICIO sin permiso' }
          : unavailable
            ? { detail: 'FICTICIO temporalmente no disponible' }
            : {
                ...site,
                credentials: [
                  { ...credential, revoked_at: revoked ? '2026-12-09T00:00:00Z' : null },
                ],
              },
      )
    }
    if (path.endsWith('/me/organizations/a/integrations/site-a/activity/'))
      return respond(200, page([]))
    if (
      path.endsWith('/me/organizations/a/integrations/site-a/credentials/credential-a/rotate/') &&
      method === 'POST'
    ) {
      await rotateResponse
      return respond(201, { credential, token })
    }
    if (
      path.endsWith('/me/organizations/a/integrations/site-a/credentials/credential-a/') &&
      method === 'DELETE'
    ) {
      revoked = true
      return route.fulfill({ status: 204, body: '' })
    }
    if (
      path.endsWith('/me/organizations/a/integrations/site-a/credentials/') &&
      method === 'POST'
    ) {
      issued = true
      return respond(201, { credential, token })
    }
    return respond(403, { detail: 'FICTICIO: ruta no permitida' })
  })
  const tab = await context.newPage()
  const errors = []
  tab.on('pageerror', (error) => errors.push(error.message))
  await tab.goto(`${origin}/__site_audit.html`)
  await tab.getByRole('button', { name: /Sitio A FICTICIO/ }).click()
  await tab.getByRole('button', { name: 'Rotar credencial' }).click()
  await tab.getByRole('dialog').getByRole('button', { name: 'Confirmar rotación' }).click()
  await tab.waitForFunction(
    () =>
      globalThis.window.__siteSetEnabled &&
      globalThis.document.querySelector('dialog button[disabled]'),
  )
  await tab.evaluate(() => globalThis.window.__siteSetEnabled(false))
  finishRotate()
  await sleep(250)
  evidence.scenarios.push({
    name: 'rotation succeeds, feature flag turns off, subsequent detail GET denies authority',
    flagOff: (await tab.getByText('Intercambio desactivado').count()) > 0,
    secretVisibleBehindDialog:
      (await tab.getByRole('region', { name: 'Credencial mostrada una sola vez' }).count()) > 0,
    dialogError: (await tab.getByRole('dialog').getByRole('alert').count()) > 0,
    tokenInStorage: await tab.evaluate(() =>
      Object.values(globalThis.localStorage).some((v) => v.includes('FICTICIO-')),
    ),
    requests: requests.map((x) => x.replace(/credential-a/g, 'credential-FICTICIA')),
    pageErrors: errors,
  })
  if (await tab.getByRole('dialog').count())
    await tab.getByRole('dialog').getByRole('button', { name: 'Cancelar' }).click()
  const deniedState = {
    name: 'after denied refresh',
    secretVisible:
      (await tab.getByRole('region', { name: 'Credencial mostrada una sola vez' }).count()) > 0,
    detailVisible: (await tab.locator('.connection-detail').count()) > 0,
    ownReloaded: requests.filter((x) => x === 'GET /api/v1/me/organizations/').length > 1,
  }
  evidence.scenarios.push(deniedState)
  save()
  assert.equal(deniedState.secretVisible, false)
  assert.equal(deniedState.detailVisible, false)
  assert.equal(deniedState.ownReloaded, true)

  phase = 'revocation'
  const revokeTab = await context.newPage()
  await revokeTab.goto(`${origin}/__site_audit.html`)
  await revokeTab.evaluate(() => globalThis.window.__siteSetEnabled(false))
  await revokeTab.getByRole('button', { name: /Sitio A FICTICIO/ }).click()
  await revokeTab.getByRole('button', { name: 'Revocar credencial' }).click()
  await revokeTab.getByRole('dialog').getByRole('button', { name: 'Confirmar revocación' }).click()
  await revokeTab.getByText('Revocada', { exact: false }).first().waitFor()
  const revokeState = {
    name: 'flag off still permits credential revocation',
    deleteSent: requests.some(
      (x) =>
        x === 'DELETE /api/v1/me/organizations/a/integrations/site-a/credentials/credential-a/',
    ),
    secretVisible:
      (await revokeTab.getByRole('region', { name: 'Credencial mostrada una sola vez' }).count()) >
      0,
  }
  evidence.scenarios.push(revokeState)
  save()
  assert.equal(revokeState.deleteSent, true)
  assert.equal(revokeState.secretVisible, false)

  const viewportChecks = []
  for (const width of [1440, 768, 390, 320]) {
    for (const theme of ['light', 'dark']) {
      await revokeTab.setViewportSize({ width, height: width === 320 ? 640 : 900 })
      await revokeTab.evaluate((value) => {
        globalThis.document.documentElement.dataset.theme = value
      }, theme)
      const sizes = await revokeTab.evaluate(() => ({
        viewport: globalThis.innerWidth,
        document: globalThis.document.documentElement.scrollWidth,
      }))
      const overflow = sizes.document > sizes.viewport + 1
      viewportChecks.push({ width, theme, overflow })
      await revokeTab.screenshot({
        path: join(tmpdir(), `radar-site-${width}-${theme}.png`),
        fullPage: true,
      })
      assert.equal(overflow, false, `Unexpected horizontal overflow at ${width}px ${theme}`)
    }
  }
  evidence.scenarios.push({ name: 'responsive flag-off panel', viewportChecks })
  save()

  phase = 'user-switch'
  const userTab = await context.newPage()
  await userTab.goto(`${origin}/__site_audit.html`)
  await userTab.getByRole('button', { name: /Sitio A FICTICIO/ }).click()
  await sleep(50)
  currentUser = 'other'
  await userTab.evaluate(() => globalThis.window.__siteSetUser('other'))
  finishDetail()
  await userTab.waitForFunction(
    () => globalThis.document.querySelector('#integration-organization')?.value === 'b',
  )
  const userState = {
    name: 'old detail response cannot repopulate another user',
    oldDetailVisible: (await userTab.locator('.connection-detail').count()) > 0,
    oldSiteVisible: (await userTab.getByRole('button', { name: /Sitio A FICTICIO/ }).count()) > 0,
  }
  evidence.scenarios.push(userState)
  save()
  assert.equal(userState.oldDetailVisible, false)
  assert.equal(userState.oldSiteVisible, false)

  currentUser = 'self'
  phase = 'issue-recoverable'
  const issueTab = await context.newPage()
  await issueTab.goto(`${origin}/__site_audit.html`)
  await issueTab.getByRole('button', { name: /Sitio A FICTICIO/ }).click()
  await issueTab.getByRole('button', { name: 'Emitir credencial' }).click()
  await issueTab.getByRole('region', { name: 'Credencial mostrada una sola vez' }).waitFor()
  await issueTab.getByRole('alert').waitFor()
  const issueState = {
    name: 'confirmed issuance keeps one-time secret on recoverable detail refresh failure',
    oneTimeSecretVisible:
      (await issueTab.getByRole('region', { name: 'Credencial mostrada una sola vez' }).count()) >
      0,
    honestSuccessNotice:
      (await issueTab.getByRole('status').filter({ hasText: 'Credencial emitida' }).count()) > 0,
    retryErrorVisible: (await issueTab.getByRole('alert').count()) > 0,
  }
  evidence.scenarios.push(issueState)
  save()
  assert.equal(issueState.oneTimeSecretVisible, true)
  assert.equal(issueState.honestSuccessNotice, true)
  assert.equal(issueState.retryErrorVisible, true)
  await issueTab.evaluate(() => globalThis.window.__siteSetEnabled(false))
  assert.equal(
    await issueTab.getByRole('region', { name: 'Credencial mostrada una sola vez' }).count(),
    0,
  )
  assert.equal(
    await issueTab.getByRole('status').filter({ hasText: 'El intercambio se desactivó' }).count(),
    1,
  )

  const localized = {}
  for (const lang of ['es', 'en', 'fr', 'pt']) {
    await issueTab.evaluate((value) => globalThis.window.__siteSetLanguage(value), lang)
    localized[lang] = await issueTab.evaluate(() =>
      globalThis.window.__siteTranslate(
        'Credencial emitida. Guarda el secreto mostrado una sola vez.',
      ),
    )
  }
  evidence.scenarios.push({
    name: 'new status copy has four languages',
    distinctLanguages: new Set(Object.values(localized)).size === 4,
  })
  save()
  assert.equal(new Set(Object.values(localized)).size, 4)

  phase = 'group-pagination'
  const groupTab = await context.newPage()
  await groupTab.goto(`${origin}/__site_audit.html`)
  await groupTab.getByRole('button', { name: 'Buscar más organizaciones administradas' }).click()
  await groupTab.locator('#integration-organization').selectOption('b')
  finishGroupPage()
  await groupTab.waitForFunction(
    () => globalThis.document.querySelector('#integration-organization')?.value === 'b',
  )
  await sleep(100)
  const groupState = {
    name: 'old organization page error cannot overwrite switched organization',
    selectedB: (await groupTab.locator('#integration-organization').inputValue()) === 'b',
    staleAlert: (await groupTab.getByRole('alert').count()) > 0,
  }
  evidence.scenarios.push(groupState)
  save()
  assert.equal(groupState.selectedB, true)
  assert.equal(groupState.staleAlert, false)
  assert.deepEqual(errors, [])
  console.log(evidencePath)
} finally {
  await browser?.close()
  await server?.close()
  rmSync(cacheDir, { recursive: true, force: true })
}
