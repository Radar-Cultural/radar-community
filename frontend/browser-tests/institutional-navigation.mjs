#!/usr/bin/env node
/* global URL, document, fetch, innerWidth, localStorage, process, setTimeout */
/** Browser contract for the optional institutional navigation. All API data are fictitious. */
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { createServer } from 'node:net'
import { join, resolve } from 'node:path'
import { tmpdir } from 'node:os'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const frontend = resolve(fileURLToPath(new URL('..', import.meta.url)))
const playwright = require(process.env.PLAYWRIGHT_MODULE || 'playwright')
const temp = await mkdtemp(join(tmpdir(), 'radar-institutional-navigation-'))
const evidence =
  process.env.EVIDENCE_DIR || join(tmpdir(), 'radar-institutional-navigation-evidence')
await mkdir(evidence, { recursive: true })
const origin = 'http://127.0.0.1'
const portalPath = '/backend-portal/institutional/'
const examplePerson = Object.freeze({
  id: 'fixture-person',
  username: 'fixture-person',
  email: 'fixture@example.test',
  public_name: 'FICTICIA',
  account_type: 'person',
  is_organizer: false,
  email_verified: true,
})
const exampleOrganization = Object.freeze({
  ...examplePerson,
  id: 'fixture-legacy-organization',
  account_type: 'organization',
})

async function availablePort() {
  const server = createServer()
  await new Promise((accept, reject) => server.once('error', reject).listen(0, '127.0.0.1', accept))
  const port = server.address().port
  await new Promise((accept) => server.close(accept))
  return port
}

const port = await availablePort()
const site = `${origin}:${port}`
const config = join(temp, 'vite.config.mjs')
const pluginVue = resolve(frontend, 'node_modules/@vitejs/plugin-vue/dist/index.mjs')
await writeFile(
  config,
  `import vue from ${JSON.stringify(pluginVue)}\nexport default { root: ${JSON.stringify(frontend)}, cacheDir: ${JSON.stringify(join(temp, 'vite-cache'))}, plugins: [vue()], server: { host: '127.0.0.1', port: ${port}, strictPort: true } }\n`,
)
const vite = spawn(resolve(frontend, 'node_modules/.bin/vite'), ['--config', config], {
  cwd: frontend,
  env: { ...process.env, VITE_BACKEND_PORTAL_URL: `${site}/backend-portal///` },
  stdio: ['ignore', 'pipe', 'pipe'],
})
let serverLog = ''
for (const stream of [vite.stdout, vite.stderr]) {
  stream.on('data', (chunk) => {
    serverLog = `${serverLog}${chunk}`.slice(-10000)
  })
}
let browser
const results = []

async function waitForVite() {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    if (vite.exitCode !== null) throw new Error(`Vite exited ${vite.exitCode}: ${serverLog}`)
    try {
      const response = await fetch(`${site}/cuenta/`)
      if (response.ok) return
    } catch {
      /* Server is starting. */
    }
    await new Promise((accept) => setTimeout(accept, 100))
  }
  throw new Error(`Vite did not become ready: ${serverLog}`)
}

function json(route, body, status = 200) {
  return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
}

async function fixturePage(name, options = {}) {
  const state = {
    user: options.user === undefined ? examplePerson : options.user,
    cap: options.cap === undefined ? true : options.cap,
    capStatus: options.capStatus || 200,
    meStatus: options.meStatus || 200,
    calls: [],
    csrfWrites: 0,
  }
  const context = await browser.newContext({
    viewport: options.viewport || { width: 1440, height: 900 },
    colorScheme: options.theme || 'light',
    reducedMotion: 'reduce',
  })
  await context.addInitScript(
    (theme) => localStorage.setItem('radar-theme', theme),
    options.theme || 'light',
  )
  const page = await context.newPage()
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.route('**/*', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.pathname === portalPath) {
      return route.fulfill({
        status: 200,
        contentType: 'text/html',
        body: '<title>FICTICIA institucional</title><h1>FICTICIA institucional</h1>',
      })
    }
    if (!url.pathname.startsWith('/api/v1/')) return route.continue()
    const path = url.pathname.slice('/api/v1'.length)
    state.calls.push(`${request.method()} ${path}`)
    if (path === '/auth/capabilities/') {
      if (state.capStatus !== 200) return json(route, { detail: 'Fallo simulado' }, state.capStatus)
      const capabilities = {
        registration_enabled: false,
        contributions_enabled: false,
        account_security_enabled: false,
        email_delivery_enabled: false,
        organization_requests_enabled: false,
        site_integrations_enabled: false,
      }
      if (state.cap !== 'absent') capabilities.institutional_enabled = state.cap
      return json(route, capabilities)
    }
    if (path === '/auth/me/')
      return state.user && state.meStatus === 200
        ? json(route, state.user)
        : json(
            route,
            { detail: 'Sin sesión ficticia' },
            state.meStatus === 200 ? 401 : state.meStatus,
          )
    if (path === '/auth/csrf/') return json(route, { csrfToken: 'fixture-only' })
    if (path === '/auth/login/' && request.method() === 'POST') {
      if (request.headers()['x-csrftoken'] === 'fixture-only') state.csrfWrites += 1
      state.user = examplePerson
      return json(route, state.user)
    }
    if (path === '/auth/logout/' && request.method() === 'POST') {
      if (request.headers()['x-csrftoken'] === 'fixture-only') state.csrfWrites += 1
      state.user = null
      return route.fulfill({ status: 204 })
    }
    if (request.method() === 'GET')
      return json(route, {
        count: 0,
        next: null,
        previous: null,
        results: [],
        enabled: false,
        subscribed: false,
      })
    return json(route, { detail: 'Operación inesperada en fixture' }, 503)
  })
  await page.goto(`${site}/cuenta/`, { waitUntil: 'domcontentloaded' })
  await page.locator('#account-title').waitFor()
  await page.locator('.account-loading').waitFor({ state: 'hidden' })
  return { page, context, state, errors, name }
}

async function noInstitution(fixture) {
  const { page } = fixture
  assert.equal(await page.locator('#agendas-organizacion').count(), 0)
  assert.equal(await page.locator('a[href="#agendas-organizacion"]').count(), 0)
  assert.equal(
    fixture.state.calls.some((call) => call.includes('/institutional/')),
    false,
  )
}

async function closeFixture(fixture) {
  assert.deepEqual(fixture.errors, [], `${fixture.name} browser errors`)
  await fixture.context.close()
  results.push({
    case: fixture.name,
    pass: true,
    calls: fixture.state.calls.filter(
      (call) => call.startsWith('GET /auth/') || call.startsWith('POST /auth/'),
    ),
  })
}

try {
  await waitForVite()
  browser = await playwright.chromium.launch({
    headless: true,
    executablePath: process.env.CHROMIUM_PATH || undefined,
    args: ['--no-sandbox'],
  })
  for (const [name, options] of [
    ['capability-absent', { cap: 'absent' }],
    ['capability-off', { cap: false }],
    ['legacy-organization', { user: exampleOrganization }],
    ['capability-failed', { capStatus: 503 }],
    ['identity-failed', { meStatus: 503 }],
  ]) {
    const fixture = await fixturePage(name, options)
    await noInstitution(fixture)
    await closeFixture(fixture)
  }
  const unverified = await fixturePage('unverified-person', {
    user: { ...examplePerson, email_verified: false },
  })
  assert.equal(await unverified.page.locator('#agendas-organizacion').count(), 1)
  assert.equal(
    await unverified.page.locator(`#agendas-organizacion a[href="${portalPath}"]`).count(),
    0,
  )
  assert.equal(
    await unverified.page.locator('#agendas-organizacion a[href="#email-security-title"]').count(),
    1,
  )
  await closeFixture(unverified)

  for (const width of [1440, 768, 390])
    for (const theme of ['light', 'dark']) {
      const name = `verified-${width}-${theme}`
      const fixture = await fixturePage(name, {
        viewport: { width, height: width === 768 ? 1024 : width === 1440 ? 900 : 844 },
        theme,
      })
      const { page } = fixture
      const section = page.locator('#agendas-organizacion')
      assert.equal(await section.count(), 1)
      assert.equal(await page.locator('a[href="#agendas-organizacion"]').count(), 1)
      const link = section.locator('a')
      assert.equal(new URL(await link.getAttribute('href'), site).href, `${site}${portalPath}`)
      assert.equal(
        await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
        true,
        `${name} horizontal overflow`,
      )
      await section.screenshot({ path: join(evidence, `${name}.png`) })
      await closeFixture(fixture)
    }

  const keyboard = await fixturePage('keyboard-320', { viewport: { width: 320, height: 768 } })
  assert.equal(
    await keyboard.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
    true,
    '320 horizontal overflow',
  )
  await keyboard.page.locator('#agendas-organizacion a').focus()
  assert.equal(
    await keyboard.page.evaluate(() => document.activeElement?.getAttribute('href')),
    `${site}${portalPath}`,
  )
  await keyboard.page.keyboard.press('Enter')
  await keyboard.page.getByRole('heading', { name: 'FICTICIA institucional' }).waitFor()
  await closeFixture(keyboard)

  const guest = await fixturePage('guest-login-logout', { user: null })
  await noInstitution(guest)
  await guest.page.locator('#account-form input[name="email"]').fill('fixture@example.test')
  await guest.page.locator('#account-form input[name="password"]').fill('fixture-only')
  await guest.page.locator('#account-form button[type="submit"]').click()
  await guest.page.locator('#agendas-organizacion').waitFor()
  await guest.page.getByRole('button', { name: 'Cerrar sesión' }).click()
  await guest.page.locator('#agendas-organizacion').waitFor({ state: 'detached' })
  await noInstitution(guest)
  assert.equal(guest.state.csrfWrites, 2, 'login and logout require CSRF')
  await closeFixture(guest)

  const report = {
    passed: results.length,
    results,
    viewportMatrix: ['1440×900', '768×1024', '390×844', '320×768 keyboard'],
    fixture: 'FICTICIA; API intercepted; no backend accounts or installations',
  }
  await writeFile(join(evidence, 'report.json'), `${JSON.stringify(report, null, 2)}\n`)
  process.stdout.write(`${JSON.stringify({ passed: results.length, evidence }, null, 2)}\n`)
} finally {
  await browser?.close()
  vite.kill('SIGTERM')
  await new Promise((accept) => vite.once('exit', accept))
  await rm(temp, { recursive: true, force: true })
}
