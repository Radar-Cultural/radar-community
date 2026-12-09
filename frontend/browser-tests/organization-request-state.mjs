/* global process, setTimeout, fetch, console, URL, document, window, innerWidth */
// Local browser contract for issue #120. All names and IDs below are fictitious.
// PLAYWRIGHT_MODULE=/absolute/path/to/playwright node browser-tests/organization-request-state.mjs
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import { cpSync, mkdtempSync, mkdirSync, symlinkSync, writeFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright')
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const temporary = mkdtempSync(join(tmpdir(), 'radar-org-state-'))
const port = Number(process.env.PORT || 5198)
const origin = `http://127.0.0.1:${port}`
const evidenceDir = process.env.EVIDENCE_DIR
if (evidenceDir) mkdirSync(evidenceDir, { recursive: true })
const idA = '00000000-0000-4000-8000-000000000101'
const idB = '00000000-0000-4000-8000-000000000102'
const userA = '00000000-0000-4000-8000-000000000111'
const userB = '00000000-0000-4000-8000-000000000112'
const now = '2026-12-09T10:00:00Z'
const make = (id, name) => ({
  id,
  kind: 'create',
  state: 'draft',
  organization_id: null,
  name,
  description: 'Descripción FICTICIA',
  website: '',
  affiliation: 'Vínculo FICTICIO',
  evidence_urls: ['https://example.test/fuente'],
  organization: null,
  feedback: '',
  created_at: now,
  updated_at: now,
  submitted_at: null,
  expires_at: null,
  closed_at: null,
})
const list = (results, next = null) => ({ count: results.length, next, previous: null, results })
const json = (route, body, status = 200) =>
  route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
const pause = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds))
const file = (path, content) => {
  mkdirSync(dirname(join(temporary, path)), { recursive: true })
  writeFileSync(join(temporary, path), content)
}
for (const path of [
  'src/components/ConfirmAction.vue',
  'src/components/RequestLoader.vue',
  'src/api/radar.ts',
  'src/api/organizations.ts',
  'src/api/organizationRequests.ts',
]) {
  mkdirSync(dirname(join(temporary, path)), { recursive: true })
  cpSync(join(root, path), join(temporary, path))
}
cpSync(
  process.env.ORG_PANEL_SOURCE || join(root, 'src/components/OrganizationRequestPanel.vue'),
  join(temporary, 'src/components/OrganizationRequestPanel.vue'),
)
file(
  'src/i18n/index.ts',
  "import { ref } from 'vue'\nexport const language = ref('es')\nexport const t = (value: string) => value\n",
)
file(
  'src/main.ts',
  `import { createApp, h, ref } from 'vue'
import OrganizationRequestPanel from './components/OrganizationRequestPanel.vue'
const userId = ref('${userA}')
const enabled = ref(true)
window.fixtureSessionEvents = 0
window.setFixtureUserId = (value: string) => { userId.value = value }
window.setFixtureEnabled = (value: boolean) => { enabled.value = value }
createApp({ render: () => h(OrganizationRequestPanel, { enabled: enabled.value, diffusor: true, userId: userId.value, onSessionChanged: () => { window.fixtureSessionEvents++ } }) }).mount('#app')
`,
)
file('index.html', '<div id="app"></div><script type="module" src="/src/main.ts"></script>')
file('package.json', '{"type":"module"}')
file(
  'vite.config.mjs',
  `import { defineConfig } from 'vite'; import vue from '@vitejs/plugin-vue'; export default defineConfig({plugins:[vue()],cacheDir:${JSON.stringify(join(temporary, 'cache'))},server:{host:'127.0.0.1',port:${port},strictPort:true}})`,
)
symlinkSync(join(root, 'node_modules'), join(temporary, 'node_modules'), 'dir')

const server = spawn(join(root, 'node_modules/.bin/vite'), ['--config', 'vite.config.mjs'], {
  cwd: temporary,
  stdio: ['ignore', 'pipe', 'pipe'],
})
let serverLog = ''
server.stdout.on('data', (data) => {
  serverLog += String(data)
})
server.stderr.on('data', (data) => {
  serverLog += String(data)
})
let browser
const results = []
async function ready() {
  for (let index = 0; index < 100; index++) {
    if (server.exitCode !== null) throw new Error(`Vite exited: ${serverLog}`)
    try {
      if ((await fetch(origin)).ok) return
    } catch {
      /* starting */
    }
    await pause(100)
  }
  throw new Error(`Vite did not start: ${serverLog}`)
}
async function run(name, route, exercise, viewport = { width: 1280, height: 800 }) {
  const page = await browser.newPage({ viewport })
  page.setDefaultTimeout(10000)
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.route('**/api/v1/**', (request) => route(request))
  try {
    await page.goto(origin, { waitUntil: 'domcontentloaded' })
    await exercise(page, page.locator('.org-intake'))
    assert.deepEqual(errors, [], `${name}: browser errors`)
    results.push({ name, passed: true, viewport })
  } catch (error) {
    console.error(
      JSON.stringify({
        name,
        errors,
        panel: (
          await page
            .locator('.org-intake')
            .innerText()
            .catch(() => '')
        ).slice(-2500),
        serverLog: serverLog.slice(-2500),
      }),
    )
    throw error
  } finally {
    await page.close()
  }
}
const api =
  (rows = [make(idA, 'FICTICIA A')], user = userA) =>
  (route) => {
    const url = new URL(route.request().url())
    if (url.pathname.endsWith('/me/organization-requests/')) return json(route, list(rows))
    if (url.pathname.endsWith('/auth/me/')) return json(route, { id: user })
    if (url.pathname.endsWith('/auth/csrf/')) return json(route, { csrfToken: 'FICTICIO' })
    return json(route, { detail: 'FICTICIO endpoint no esperado' }, 404)
  }
try {
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
    args: ['--no-sandbox'],
  })
  await ready()
  await run(
    'dirty-switch-cancel-confirm-focus',
    api([make(idA, 'FICTICIA A'), make(idB, 'FICTICIA B')]),
    async (page, section) => {
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).click()
      await section.getByLabel('Tu vínculo con la organización').fill('CAMBIO FICTICIO SIN GUARDAR')
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA B' }).click()
      const dialog = section.getByRole('dialog', { name: 'Descartar cambios sin guardar' })
      await dialog.waitFor()
      await dialog.getByRole('button', { name: 'Cancelar' }).click()
      assert.equal(
        await section.getByLabel('Tu vínculo con la organización').inputValue(),
        'CAMBIO FICTICIO SIN GUARDAR',
      )
      await page.waitForFunction(
        () => document.activeElement?.getAttribute('aria-label') === 'Ver solicitud: FICTICIA B',
      )
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA B' }).click()
      await dialog.getByRole('button', { name: 'Descartar cambios', exact: true }).click()
      await page.waitForFunction(
        () => document.querySelector('.org-intake input[maxlength="255"]')?.value === 'FICTICIA B',
      )
      assert.equal(
        await section.getByLabel('Nombre oficial de la organización').inputValue(),
        'FICTICIA B',
      )
      await page.waitForFunction(
        () => document.activeElement?.textContent?.trim() === 'Detalle de la solicitud',
      )
    },
  )
  let releaseSearch
  const heldSearch = new Promise((resolve) => {
    releaseSearch = resolve
  })
  await run(
    'old-search-ignored-after-new-form',
    async (route) => {
      const path = new URL(route.request().url()).pathname
      if (path.endsWith('/organizations/')) {
        await heldSearch
        return json(
          route,
          list([{ id: idB, name: 'FICTICIA resultado viejo', slug: 'vieja', verified: true }]),
        )
      }
      return api([])(route)
    },
    async (page, section) => {
      await section.getByRole('button', { name: 'Nueva solicitud' }).first().click()
      await section.getByRole('combobox', { name: 'Tipo de solicitud' }).selectOption('claim')
      await section
        .getByRole('searchbox', { name: 'Buscar organización pública' })
        .fill('consulta vieja')
      await section.getByRole('button', { name: 'Buscar', exact: true }).click()
      await section.getByText('Buscando organizaciones…').waitFor()
      await section.getByRole('button', { name: 'Nueva solicitud' }).first().click()
      const dialog = section.getByRole('dialog', { name: 'Descartar cambios sin guardar' })
      await dialog.getByRole('button', { name: 'Descartar cambios', exact: true }).click()
      await page.waitForFunction(
        () => document.querySelector('.org-intake select')?.value === 'create',
      )
      await section.getByRole('combobox', { name: 'Tipo de solicitud' }).selectOption('claim')
      releaseSearch()
      await pause(150)
      assert.equal(await section.locator('.search-results').count(), 0)
      assert.equal(
        await section.getByRole('searchbox', { name: 'Buscar organización pública' }).inputValue(),
        '',
      )
    },
  )
  let requestUser = userA
  await run(
    'identity-change-clears-private-form',
    (route) => {
      const path = new URL(route.request().url()).pathname
      if (path.endsWith('/auth/me/')) return json(route, { id: requestUser })
      if (path.endsWith('/me/organization-requests/'))
        return json(
          route,
          list([requestUser === userA ? make(idA, 'FICTICIA A') : make(idB, 'FICTICIA B')]),
        )
      return api()(route)
    },
    async (page, section) => {
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).click()
      requestUser = userB
      await section.getByRole('button', { name: 'Actualizar solicitudes y equipos' }).click()
      await section.getByText('Tu sesión cambió. Vuelve a consultar tu cuenta.').waitFor()
      assert.equal(await page.evaluate(() => window.fixtureSessionEvents), 1)
      assert.equal(await section.locator('.request-form').count(), 0)
      assert.equal(await section.locator('.requests li').count(), 0)
      await page.evaluate((id) => window.setFixtureUserId(id), userB)
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA B' }).waitFor()
      assert.equal(await section.locator('.request-form').count(), 0)
    },
  )
  let releaseOldPage
  const heldOldPage = new Promise((resolve) => {
    releaseOldPage = resolve
  })
  let oldPageStarted = false
  let activeUser = userA
  await run(
    'stale-page-response-ignored-after-prop-change',
    async (route) => {
      const url = new URL(route.request().url())
      if (url.pathname.endsWith('/auth/me/')) return json(route, { id: activeUser })
      if (url.pathname.endsWith('/me/organization-requests/')) {
        if (url.searchParams.get('page') === '2') {
          oldPageStarted = true
          await heldOldPage
          return json(route, list([make(idA, 'FICTICIA página vieja')]))
        }
        return json(
          route,
          activeUser === userA
            ? list([make(idA, 'FICTICIA A')], '/api/v1/me/organization-requests/?page=2')
            : list([make(idB, 'FICTICIA B')]),
        )
      }
      return api()(route)
    },
    async (page, section) => {
      await section.locator('nav').getByRole('button', { name: 'Siguiente' }).click()
      for (let attempt = 0; attempt < 100 && !oldPageStarted; attempt++) await pause(10)
      assert.equal(oldPageStarted, true)
      activeUser = userB
      await page.evaluate((id) => window.setFixtureUserId(id), userB)
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA B' }).waitFor()
      releaseOldPage()
      await pause(150)
      assert.equal(
        await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).count(),
        0,
      )
      assert.equal(
        await section.getByRole('button', { name: 'Ver solicitud: FICTICIA página vieja' }).count(),
        0,
      )
      assert.equal(await section.locator('.request-form').count(), 0)
    },
  )
  let list403 = false
  await run(
    'private-403-clears-form-and-list',
    (route) => {
      const path = new URL(route.request().url()).pathname
      if (path.endsWith('/me/organization-requests/')) {
        return json(
          route,
          list403 ? { detail: 'FICTICIO denegado' } : list([make(idA, 'FICTICIA A')]),
          list403 ? 403 : 200,
        )
      }
      return api()(route)
    },
    async (page, section) => {
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).click()
      list403 = true
      await section.getByRole('button', { name: 'Actualizar solicitudes y equipos' }).click()
      await section.getByText('Tu sesión cambió. Vuelve a consultar tu cuenta.').waitFor()
      assert.equal(await page.evaluate(() => window.fixtureSessionEvents), 0)
      assert.equal(await section.locator('.request-form').count(), 0)
      assert.equal(await section.locator('.requests li').count(), 0)
    },
  )
  let releasePatch
  const heldPatch = new Promise((resolve) => {
    releasePatch = resolve
  })
  let patchStarted = false
  let mutationUser = userA
  await run(
    'stale-mutation-ignored-after-identity-change',
    async (route) => {
      const request = route.request(),
        path = new URL(request.url()).pathname
      if (path.endsWith('/auth/me/')) return json(route, { id: mutationUser })
      if (path.endsWith('/me/organization-requests/') && request.method() === 'GET')
        return json(
          route,
          list([mutationUser === userA ? make(idA, 'FICTICIA A') : make(idB, 'FICTICIA B')]),
        )
      if (path.endsWith('/auth/csrf/')) return json(route, { csrfToken: 'FICTICIO' })
      if (path.endsWith(`/${idA}/`) && request.method() === 'PATCH') {
        patchStarted = true
        await heldPatch
        return json(route, { ...make(idA, 'FICTICIA A'), affiliation: 'CAMBIO FICTICIO' })
      }
      return json(route, { detail: 'FICTICIO endpoint no esperado' }, 404)
    },
    async (page, section) => {
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).click()
      await section.getByLabel('Tu vínculo con la organización').fill('CAMBIO FICTICIO')
      await section.getByRole('button', { name: 'Guardar borrador privado' }).click()
      for (let attempt = 0; attempt < 100 && !patchStarted; attempt++) await pause(10)
      assert.equal(patchStarted, true)
      mutationUser = userB
      await page.evaluate((id) => window.setFixtureUserId(id), userB)
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA B' }).waitFor()
      releasePatch()
      await pause(150)
      assert.equal(await section.locator('.request-form').count(), 0)
      assert.equal((await section.innerText()).includes('Solicitud guardada en privado.'), false)
    },
  )
  await run(
    'mutation-403-clears-private-state',
    (route) => {
      const request = route.request(),
        path = new URL(request.url()).pathname
      if (path.endsWith('/auth/csrf/')) return json(route, { csrfToken: 'FICTICIO' })
      if (path.endsWith(`/${idA}/`) && request.method() === 'PATCH')
        return json(route, { detail: 'FICTICIO denegado' }, 403)
      return api()(route)
    },
    async (_page, section) => {
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).click()
      await section.getByLabel('Tu vínculo con la organización').fill('CAMBIO FICTICIO')
      await section.getByRole('button', { name: 'Guardar borrador privado' }).click()
      await section.getByText('Tu sesión cambió. Vuelve a consultar tu cuenta.').waitFor()
      assert.equal(await section.locator('.request-form').count(), 0)
      assert.equal(await section.locator('.requests li').count(), 0)
    },
  )
  let current = make(idA, 'FICTICIA escritura')
  let patchCount = 0,
    submitCount = 0,
    deleteCount = 0,
    failNextList = false
  await run(
    'mutations-recover-and-delete-204-before-list-error',
    (route) => {
      const request = route.request(),
        path = new URL(request.url()).pathname,
        method = request.method()
      if (path.endsWith('/auth/me/')) return json(route, { id: userA })
      if (path.endsWith('/auth/csrf/')) return json(route, { csrfToken: 'FICTICIO' })
      if (path.endsWith('/me/organization-requests/') && method === 'GET') {
        if (failNextList) {
          failNextList = false
          return json(route, { detail: 'FICTICIO fallo de lista' }, 503)
        }
        return json(route, list([current]))
      }
      if (path.endsWith(`/${idA}/`) && method === 'PATCH') {
        assert.equal(request.headers()['x-csrftoken'], 'FICTICIO')
        patchCount++
        if (patchCount === 1) return json(route, { detail: 'FICTICIO fallo guardado' }, 503)
        current = { ...current, ...JSON.parse(request.postData()) }
        return json(route, current)
      }
      if (path.endsWith(`/${idA}/submit/`) && method === 'POST') {
        assert.equal(request.headers()['x-csrftoken'], 'FICTICIO')
        submitCount++
        if (submitCount === 1) return json(route, { detail: 'FICTICIO fallo envío' }, 503)
        current = { ...current, state: 'submitted' }
        return json(route, current)
      }
      if (path.endsWith(`/${idA}/`) && method === 'DELETE') {
        assert.equal(request.headers()['x-csrftoken'], 'FICTICIO')
        deleteCount++
        if (deleteCount === 1) return json(route, { detail: 'FICTICIO fallo retirada' }, 503)
        current = { ...current, state: 'withdrawn' }
        failNextList = true
        return route.fulfill({ status: 204, body: '' })
      }
      return json(route, { detail: 'FICTICIO endpoint no esperado' }, 404)
    },
    async (_page, section) => {
      await section.getByRole('button', { name: 'Ver solicitud: FICTICIA escritura' }).click()
      const affiliation = section.getByLabel('Tu vínculo con la organización')
      await affiliation.fill('FICTICIA edición')
      await section.getByRole('button', { name: 'Guardar borrador privado' }).click()
      await section.getByRole('alert').waitFor()
      assert.equal(await affiliation.inputValue(), 'FICTICIA edición')
      await section.getByRole('button', { name: 'Guardar borrador privado' }).click()
      await section.getByText('Solicitud guardada en privado. Aún no se ha enviado.').waitFor()
      const checks = section.locator('.submission input[type=checkbox]')
      await checks.nth(0).check()
      await checks.nth(1).check()
      await section.getByRole('button', { name: 'Enviar solicitud a revisión' }).click()
      await section.getByRole('alert').waitFor()
      assert.equal(await checks.nth(0).isChecked(), true)
      await section.getByRole('button', { name: 'Enviar solicitud a revisión' }).click()
      await section.getByText('Solicitud enviada a revisión. Consulta aquí la respuesta.').waitFor()
      await section
        .locator('.request-form')
        .getByRole('button', { name: 'Retirar solicitud' })
        .click()
      await section
        .getByRole('dialog', { name: 'Retirar solicitud' })
        .getByRole('button', { name: 'Retirar solicitud' })
        .click()
      await section.getByRole('alert').waitFor()
      assert.equal(await section.locator('.request-form').count(), 1)
      await section
        .locator('.request-form')
        .getByRole('button', { name: 'Retirar solicitud' })
        .click()
      await section
        .getByRole('dialog', { name: 'Retirar solicitud' })
        .getByRole('button', { name: 'Retirar solicitud' })
        .click()
      await section.getByRole('button', { name: 'Reintentar' }).waitFor()
      assert.equal((await section.locator('.requests').innerText()).includes('En revisión'), false)
      assert.equal((await section.locator('.requests').innerText()).includes('Retirada'), true)
      assert.equal((await section.innerText()).includes('Solicitud retirada.'), true)
      assert.equal(patchCount, 2)
      assert.equal(submitCount, 2)
      assert.equal(deleteCount, 2)
    },
  )
  await run('flag-off-keeps-read-only', api(), async (page, section) => {
    await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).waitFor()
    await page.evaluate(() => window.setFixtureEnabled(false))
    assert.equal(await section.getByRole('button', { name: 'Nueva solicitud' }).count(), 0)
    await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).click()
    assert.equal(await section.locator('.read-details').count(), 1)
  })
  for (const [width, height] of [
    [1440, 900],
    [768, 1024],
    [390, 844],
    [320, 740],
  ]) {
    for (const theme of ['light', 'dark']) {
      await run(
        `layout-${width}-${theme}`,
        api(),
        async (page, section) => {
          await page.evaluate((value) => (document.documentElement.dataset.theme = value), theme)
          await section.getByRole('button', { name: 'Ver solicitud: FICTICIA A' }).waitFor()
          const bounds = await section.evaluate((node) => ({
            left: node.getBoundingClientRect().left,
            right: node.getBoundingClientRect().right,
          }))
          assert.ok(bounds.left >= 0 && bounds.right <= width + 1, JSON.stringify(bounds))
          assert.equal(
            await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
            true,
          )
          if (evidenceDir)
            await page.screenshot({
              path: join(evidenceDir, `organization-request-${width}-${theme}.png`),
              fullPage: true,
            })
        },
        { width, height },
      )
    }
  }
  console.log(JSON.stringify({ result: 'PASS', cases: results }, null, 2))
} finally {
  await browser?.close()
  server.kill('SIGTERM')
  rmSync(temporary, { recursive: true, force: true })
}
