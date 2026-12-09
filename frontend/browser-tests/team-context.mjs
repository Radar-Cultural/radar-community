// Optional browser regression outside CI/npm test; Playwright is not a project dependency.
// From frontend/: node browser-tests/team-context.mjs
// Set RADAR_PLAYWRIGHT_MODULE to an absolute Playwright index.mjs if installed elsewhere.
// Optional RADAR_CHROMIUM_PATH, RADAR_FRONTEND_ROOT, RADAR_TEAM_EVIDENCE_PATH.
// Vite mounts the real TeamPanel.vue. Every API response is FICTITIOUS; no backend,
// email, clipboard, external network or real invitation is used. Evidence contains
// only whether a private invitation exists, never its token or link.

import assert from 'node:assert/strict'
import console from 'node:console'
import { randomBytes } from 'node:crypto'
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
  process.env.RADAR_TEAM_EVIDENCE_PATH ||
    join(tmpdir(), `radar-team-context-${Date.now()}-${process.pid}.json`),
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

const fixtureId = 'virtual:radar-team-context-regression'
const fixturePlugin = {
  name: 'radar-team-context-regression',
  resolveId(id) {
    if (id === fixtureId) return `\0${fixtureId}`
  },
  load(id) {
    if (id !== `\0${fixtureId}`) return
    return `
      import { createApp, h, reactive, ref } from 'vue'
      import TeamPanel from '/src/components/TeamPanel.vue'
      import '/src/styles/base.css'
      import '/src/styles/flows.css'
      const props = reactive({ enabled: true, userId: 'user-self', emailEnabled: false })
      const panel = ref(null)
      const Root = { setup() { return () => h(TeamPanel, { ...props, ref: panel }) } }
      let app = null
      window.__setUserId = (id) => { props.userId = id }
      window.__reloadTeams = () => panel.value?.reload()
      window.__mountTeams = () => {
        if (app) app.unmount()
        document.querySelector('#app').replaceChildren()
        app = createApp(Root)
        app.mount('#app')
      }
      window.__unmountTeams = () => {
        app?.unmount()
        app = null
        document.querySelector('#app').replaceChildren()
      }
      window.__mountTeams()
    `
  },
  configureServer(server) {
    server.middlewares.use(async (req, res, next) => {
      if (req.url?.split('?')[0] !== '/__team_fixture.html') return next()
      const html = `<!doctype html><html lang="es"><head><meta charset="utf-8"></head>
        <body><button id="external-focus" type="button">Control FICTICIO externo</button><main id="app"></main><script type="module">import '${fixtureId}'</script></body></html>`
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
const cacheDir = mkdtempSync(join(tmpdir(), 'radar-team-vite-'))
const evidence = { fixture: 'REAL TeamPanel.vue; FICTITIOUS API', scenarios: [] }
const privateToken = randomBytes(32).toString('base64url')
let server
let browser

function saveEvidence() {
  writeFileSync(evidencePath, JSON.stringify(evidence, null, 2))
  console.log(`Team context evidence: ${evidencePath}`)
}

const membership = (team, userId, role, id) => ({
  id,
  user_id: userId,
  public_name: userId === 'user-self' ? 'FICTICIA · Persona actual' : `FICTICIA · ${id}`,
  role,
  active: true,
  organization: {
    id: team,
    slug: team,
    name: `Equipo ${team.toUpperCase()} FICTICIO`,
    verified: true,
  },
})
const pageOf = (results) => ({ count: results.length, next: null, previous: null, results })
const invitation = (team) => ({
  id: `inv-${team}-existing`,
  email: `${team}-invitation@example.test`,
  role: 'editor',
  expires_at: '2027-01-01T12:00:00Z',
  state: 'pending',
  delivery_status: 'manual',
})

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
  const context = await browser.newContext({ viewport: { width: 900, height: 900 } })
  await context.addInitScript(() => {
    globalThis.window.__unsafeCalls = []
    Object.defineProperty(globalThis.navigator, 'clipboard', {
      configurable: true,
      value: {
        writeText() {
          globalThis.window.__unsafeCalls.push('clipboard')
          throw new Error('Clipboard is forbidden in this fixture')
        },
      },
    })
  })
  const api = {
    calls: [],
    unsafe: [],
    holds: new Map(),
    userId: 'user-self',
    bRole: 'admin',
    bOtherRole: 'editor',
    invitationNumber: 0,
  }
  const respond = async (route, key, status, body) => {
    const hold = api.holds.get(key)
    if (hold) {
      api.holds.delete(key)
      const result = await hold.promise
      status = result.status
      body = result.body
    }
    return route.fulfill({ status, json: body }).catch(() => undefined)
  }
  await context.route('**/*', async (route) => {
    const request = route.request()
    const url = new URL(request.url())
    if (url.origin !== origin) return route.abort()
    if (!url.pathname.startsWith('/api/v1/')) return route.continue()
    const path = url.pathname
    const method = request.method()
    api.calls.push({ path, method })
    if (method === 'GET' && path.endsWith('/auth/csrf/'))
      return route.fulfill({ status: 200, json: { csrfToken: 'fixture-csrf' } })
    if (method === 'GET' && path.endsWith('/me/organizations/')) {
      const teams =
        api.userId === 'user-self' ? [membership('a', 'user-self', 'admin', 'a-self')] : []
      if (api.userId === 'user-self' && api.bRole !== 'absent')
        teams.push(membership('b', 'user-self', api.bRole, 'b-self'))
      return respond(route, 'own', 200, pageOf(teams))
    }
    for (const team of ['a', 'b']) {
      if (path.endsWith(`/organizations/${team}/members/`) && method === 'GET') {
        const allowed = api.userId === 'user-self' && (team === 'a' || api.bRole === 'admin')
        const members =
          team === 'a'
            ? [
                membership('a', 'user-self', 'admin', 'a-self'),
                membership('a', 'other', 'admin', 'a-other'),
              ]
            : [
                membership('b', 'user-self', api.bRole, 'b-self'),
                membership('b', 'other', api.bOtherRole, 'b-other'),
              ]
        return respond(
          route,
          `members:${team}`,
          allowed ? 200 : 404,
          allowed ? pageOf(members) : { detail: 'FICTITIOUS denied' },
        )
      }
      if (path.endsWith(`/organizations/${team}/invitations/`) && method === 'GET') {
        const allowed = api.userId === 'user-self' && (team === 'a' || api.bRole === 'admin')
        return respond(
          route,
          `invitations:${team}`,
          allowed ? 200 : 404,
          allowed ? pageOf([invitation(team)]) : { detail: 'FICTITIOUS denied' },
        )
      }
      if (path.endsWith(`/organizations/${team}/invitations/`) && method === 'POST') {
        api.invitationNumber++
        return respond(route, `invite:${team}`, 201, {
          id: `inv-${team}-new-${api.invitationNumber}`,
          token: privateToken,
          expires_at: '2027-01-01T12:00:00Z',
          delivery_status: 'manual',
        })
      }
      if (path.endsWith(`/organizations/${team}/members/b-other/`) && method === 'PATCH') {
        const action = request.postDataJSON()?.action
        const nextRole = action === 'promote' ? 'admin' : 'editor'
        return respond(route, `patch:${team}`, 200, membership(team, 'other', nextRole, 'b-other'))
      }
    }
    api.unsafe.push(`${method} ${path}`)
    return route.fulfill({ status: 403, json: { detail: 'FICTITIOUS route denied' } })
  })
  const page = await context.newPage()
  const pageErrors = []
  page.on('pageerror', (error) => pageErrors.push(error.message))
  const panel = page.locator('.team-panel')
  const selectedName = async () => {
    const heading = panel.locator('.team-management h3').first()
    return (await heading.count()) ? (await heading.textContent())?.trim() || null : null
  }
  const record = async (name) => {
    evidence.scenarios.push({
      name,
      selected: await selectedName(),
      issuedVisible: (await panel.locator('.team-issued').count()) > 0,
      adminFormVisible: (await panel.locator('.team-invite').count()) > 0,
      membersLoading: (await panel.getByText('Consultando integrantes…').count()) > 0,
      invitationsLoading: (await panel.getByText('Consultando invitaciones…').count()) > 0,
      alertVisible: (await panel.getByRole('alert').count()) > 0,
      noticeVisible: (await panel.getByRole('status').count()) > 0,
      calls: api.calls.length,
    })
    saveEvidence()
  }
  const teamButton = (name) =>
    panel.locator('.team-list li').filter({ hasText: name }).getByRole('button')
  const reload = () => page.evaluate(() => globalThis.window.__reloadTeams())
  const issuedVisible = () => panel.locator('.team-issued').count()

  await page.goto(`${origin}/__team_fixture.html`, { waitUntil: 'domcontentloaded' })
  await teamButton('Equipo A FICTICIO').waitFor({ timeout: 5000 })

  const aMembers = deferred(),
    aInvitations = deferred(),
    bMembers = deferred(),
    bInvitations = deferred()
  api.holds.set('members:a', aMembers)
  api.holds.set('invitations:a', aInvitations)
  api.holds.set('members:b', bMembers)
  api.holds.set('invitations:b', bInvitations)
  await teamButton('Equipo A FICTICIO').click()
  await waitForCall(api.calls, ({ path }) => path.endsWith('/organizations/a/members/'))
  await waitForCall(api.calls, ({ path }) => path.endsWith('/organizations/a/invitations/'))
  await teamButton('Equipo B FICTICIO').click()
  await waitForCall(api.calls, ({ path }) => path.endsWith('/organizations/b/members/'))
  await waitForCall(api.calls, ({ path }) => path.endsWith('/organizations/b/invitations/'))
  aMembers.resolve({ status: 503, body: { detail: 'FICTITIOUS stale A failure' } })
  aInvitations.resolve({ status: 503, body: { detail: 'FICTITIOUS stale A failure' } })
  await sleep(100)
  await record('stale A failure while B is loading')
  assert.equal(await selectedName(), 'Equipo B FICTICIO')
  assert.equal(await panel.getByRole('alert').count(), 0)
  assert.equal(await panel.getByText('Consultando integrantes…').count(), 1)
  assert.equal(await panel.getByText('Consultando invitaciones…').count(), 1)
  bMembers.resolve({
    status: 200,
    body: pageOf([
      membership('b', 'user-self', 'admin', 'b-self'),
      membership('b', 'other', 'editor', 'b-other'),
    ]),
  })
  bInvitations.resolve({ status: 200, body: pageOf([invitation('b')]) })
  await panel.getByText('FICTICIA · b-other').waitFor({ timeout: 5000 })
  await panel.getByText('b-invitation@example.test').waitFor({ timeout: 5000 })
  await record('B data wins after old A responses')
  assert.equal(await panel.getByText('a-invitation@example.test').count(), 0)

  await panel.locator('#team-email').fill('target@example.test')
  await panel.getByRole('button', { name: 'Crear invitación' }).click()
  await panel.locator('.team-issued').waitFor({ timeout: 5000 })
  await record('private invitation belongs to B')
  await teamButton('Equipo A FICTICIO').click()
  assert.equal(await issuedVisible(), 0)
  await teamButton('Equipo B FICTICIO').click()
  await panel.locator('.team-invite').waitFor({ timeout: 5000 })
  assert.equal(await issuedVisible(), 0)
  await panel.locator('#team-email').fill('target-again@example.test')
  await panel.getByRole('button', { name: 'Crear invitación' }).click()
  await panel.locator('.team-issued').waitFor({ timeout: 5000 })
  await record('switching teams discards the old private invitation')
  api.bRole = 'editor'
  await reload()
  await record('B demoted to editor')
  assert.equal(await issuedVisible(), 0)
  assert.equal(await panel.locator('.team-invite').count(), 0)
  api.bRole = 'admin'
  await reload()
  await record('B restored to admin without old invitation')
  assert.equal(await issuedVisible(), 0)
  api.bRole = 'absent'
  await reload()
  await record('B membership removed')
  assert.equal(await panel.locator('.team-management').count(), 0)
  api.bRole = 'admin'
  await reload()
  await teamButton('Equipo B FICTICIO').click()
  await panel.locator('.team-invite').waitFor({ timeout: 5000 })
  assert.equal(await issuedVisible(), 0)

  const patchHold = deferred()
  api.holds.set('patch:b', patchHold)
  await panel
    .locator('.team-members li')
    .filter({ hasText: 'FICTICIA · b-other' })
    .getByRole('button', { name: 'Dar administración' })
    .click()
  await page.getByRole('dialog').getByRole('button', { name: 'Confirmar' }).click()
  await waitForCall(
    api.calls,
    ({ path, method }) => method === 'PATCH' && path.endsWith('/organizations/b/members/b-other/'),
  )
  api.bRole = 'editor'
  patchHold.resolve({ status: 200, body: membership('b', 'other', 'admin', 'b-other') })
  await panel.locator('.team-management').waitFor({ state: 'detached', timeout: 5000 })
  await sleep(100)
  await record('PATCH completion followed by denied admin GET closes management and restores focus')
  const activeAfterDeniedGet = await page.evaluate(() => ({
    id: globalThis.document.activeElement?.id,
    tag: globalThis.document.activeElement?.tagName,
    text: globalThis.document.activeElement?.textContent?.trim().slice(0, 60),
  }))
  assert.equal(activeAfterDeniedGet.id, 'teams-title', JSON.stringify(activeAfterDeniedGet))
  assert.equal(await panel.locator('.team-invite').count(), 0)
  assert.equal(await panel.locator('.team-issued').count(), 0)
  assert.equal(await panel.getByText('Se actualizó el acceso del integrante.').count(), 0)
  assert.equal(await teamButton('Equipo B FICTICIO').count(), 1)

  api.bRole = 'admin'
  await reload()
  const deniedInvitations = deferred()
  api.holds.set('invitations:b', deniedInvitations)
  const beforeDeniedInvitations = api.calls.length
  await teamButton('Equipo B FICTICIO').click()
  await panel.locator('.team-invite').waitFor({ timeout: 5000 })
  await waitForCall(
    api.calls,
    ({ path }, index) =>
      index >= beforeDeniedInvitations && path.endsWith('/organizations/b/invitations/'),
  )
  await page.locator('#external-focus').focus()
  deniedInvitations.resolve({ status: 403, body: { detail: 'FICTITIOUS denied' } })
  await panel.locator('.team-management').waitFor({ state: 'detached', timeout: 5000 })
  const externalFocusAfterDenied = await page.evaluate(() => ({
    id: globalThis.document.activeElement?.id,
    tag: globalThis.document.activeElement?.tagName,
    text: globalThis.document.activeElement?.textContent?.trim().slice(0, 60),
  }))
  assert.equal(
    await page
      .locator('#external-focus')
      .evaluate((button) => globalThis.document.activeElement === button),
    true,
    JSON.stringify(externalFocusAfterDenied),
  )
  await record('denied admin GET preserves focus on an outside control')

  const deniedWithCloseFocused = deferred()
  api.holds.set('invitations:b', deniedWithCloseFocused)
  const beforeCloseDenied = api.calls.length
  await teamButton('Equipo B FICTICIO').click()
  await waitForCall(
    api.calls,
    ({ path }, index) =>
      index >= beforeCloseDenied && path.endsWith('/organizations/b/invitations/'),
  )
  await panel.getByRole('button', { name: 'Cerrar gestión del equipo' }).focus()
  deniedWithCloseFocused.resolve({ status: 403, body: { detail: 'FICTITIOUS denied' } })
  await panel.locator('.team-management').waitFor({ state: 'detached', timeout: 5000 })
  await page.waitForFunction(() => globalThis.document.activeElement?.id === 'teams-title')
  await record('denied read removes focused close-management control and restores heading focus')

  const pendingOwnReload = deferred()
  api.holds.set('own', pendingOwnReload)
  const beforeFocusedReload = api.calls.length
  await teamButton('Equipo A FICTICIO').focus()
  const focusedReload = reload()
  await waitForCall(
    api.calls,
    ({ path }, index) => index >= beforeFocusedReload && path.endsWith('/me/organizations/'),
  )
  await panel.getByText('Consultando tus equipos…').waitFor({ timeout: 5000 })
  await page.waitForFunction(() => globalThis.document.activeElement?.id === 'teams-title')
  pendingOwnReload.resolve({
    status: 200,
    body: pageOf([
      membership('a', 'user-self', 'admin', 'a-self'),
      membership('b', 'user-self', 'admin', 'b-self'),
    ]),
  })
  await focusedReload
  await record('own-team reload replaces focused list control and restores heading focus')
  await teamButton('Equipo B FICTICIO').click()
  await panel.locator('.team-invite').waitFor({ timeout: 5000 })
  const inviteHold = deferred()
  api.holds.set('invite:b', inviteHold)
  const beforeLateInvite = api.calls.length
  await panel.locator('#team-email').fill('late@example.test')
  await panel.getByRole('button', { name: 'Crear invitación' }).click()
  await waitForCall(
    api.calls,
    ({ path, method }, index) =>
      index >= beforeLateInvite &&
      method === 'POST' &&
      path.endsWith('/organizations/b/invitations/'),
  )
  api.bRole = 'editor'
  await reload()
  inviteHold.resolve({
    status: 201,
    body: {
      id: 'inv-b-late',
      token: privateToken,
      expires_at: '2027-01-01T12:00:00Z',
      delivery_status: 'manual',
    },
  })
  await sleep(100)
  api.bRole = 'admin'
  await reload()
  await teamButton('Equipo B FICTICIO').click()
  await record('late B invitation response cannot reappear after role restoration')
  assert.equal(await issuedVisible(), 0)

  await panel.locator('#team-email').fill('identity@example.test')
  await panel.getByRole('button', { name: 'Crear invitación' }).click()
  await panel.locator('.team-issued').waitFor({ timeout: 5000 })
  api.userId = 'other-user'
  await page.evaluate(() => globalThis.window.__setUserId('other-user'))
  await panel.locator('.team-panel__empty').waitFor({ timeout: 5000 })
  await record('user identity changed')
  assert.equal(await issuedVisible(), 0)
  assert.equal(await panel.locator('.team-management').count(), 0)
  const oldOwn = deferred()
  api.holds.set('own', oldOwn)
  const beforeOldReload = api.calls.length
  const pendingReload = reload()
  await waitForCall(
    api.calls,
    ({ path }, index) => index >= beforeOldReload && path.endsWith('/me/organizations/'),
  )
  await page.evaluate(() => globalThis.window.__unmountTeams())
  oldOwn.resolve({ status: 200, body: pageOf([membership('b', 'user-self', 'admin', 'b-self')]) })
  await pendingReload.catch(() => undefined)
  await page.evaluate(() => globalThis.window.__mountTeams())
  await sleep(100)
  await record('old own-team result after unmount cannot restore prior identity')
  assert.equal(await panel.locator('.team-issued').count(), 0)
  assert.equal(await panel.getByText('Equipo B FICTICIO').count(), 0)
  assert.deepEqual(api.unsafe, [])
  assert.deepEqual(await page.evaluate(() => globalThis.window.__unsafeCalls), [])
  assert.deepEqual(pageErrors, [])
  assert.equal(
    await page.evaluate(
      (secret) =>
        [globalThis.localStorage, globalThis.sessionStorage].some((storage) =>
          Object.entries(storage).some(
            ([key, value]) => /invitation|token/i.test(key) || value.includes(secret),
          ),
        ),
      privateToken,
    ),
    false,
  )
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
