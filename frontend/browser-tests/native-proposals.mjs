/* global process, fetch, setTimeout, console, document, window, innerWidth, URL, structuredClone */
// Browser regression for #119. All names, identities and API responses are fictitious.
// BASELINE=1 removes only the new own-list identity check from the temporary fixture.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { createRequire } from 'node:module'
import {
  cpSync,
  mkdtempSync,
  mkdirSync,
  readFileSync,
  realpathSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright')
const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const temporary = mkdtempSync(join(tmpdir(), 'radar-native-proposals-'))
const port = Number(process.env.PORT || 5204)
const origin = `http://127.0.0.1:${port}`
const evidenceDir = process.env.EVIDENCE_DIR
if (evidenceDir) mkdirSync(evidenceDir, { recursive: true })
const file = (path, body) => {
  mkdirSync(dirname(join(temporary, path)), { recursive: true })
  writeFileSync(join(temporary, path), body)
}
for (const path of [
  'src/components/CommunityComposer.vue',
  'src/components/ConfirmAction.vue',
  'src/components/RequestLoader.vue',
  'src/api/radar.ts',
  'src/api/proposals.ts',
  'src/styles/accessibility.css',
  'src/styles/base.css',
  'src/styles/flows.css',
]) {
  mkdirSync(dirname(join(temporary, path)), { recursive: true })
  cpSync(join(root, path), join(temporary, path))
}
let boardSource = readFileSync(join(root, 'src/components/NativeProposalBoard.vue'), 'utf8')
if (process.env.BASELINE === '1') {
  const begin = boardSource.indexOf('    const user = await currentUser()\n')
  const end = boardSource.indexOf('    own.value = data.results\n', begin)
  assert.ok(begin > 0 && end > begin, 'Identity check marker changed; update the baseline fixture.')
  boardSource = boardSource.slice(0, begin) + boardSource.slice(end)
}
file('src/components/NativeProposalBoard.vue', boardSource)
file(
  'src/i18n/index.ts',
  "import { ref } from 'vue'\nexport const language = ref('es')\nexport const t = (value: string) => value\n",
)
file(
  'src/api/github.ts',
  "export const repositoryUrl = 'https://github.com/Radar-Cultural/radar-community'\nexport const publicGithubLink = (url: string) => url\n",
)
file(
  'src/main.ts',
  `import { createApp, h, reactive } from 'vue'
import CommunityComposer from './components/CommunityComposer.vue'
import './styles/accessibility.css'
import './styles/base.css'
import './styles/flows.css'
const state = reactive({ userId: 'A', signedIn: true, enabled: true })
window.observedIds = []
window.setFixtureEnabled = (value: boolean) => { state.enabled = value }
const observed = (id: string) => { window.observedIds.push(id); state.userId = id }
createApp({ render: () => h('main', { class: 'page-width' }, [
  h('p', 'PRUEBA FICTICIA · Sin cuentas reales'),
  h('section', { 'data-kind': 'suggestion' }, h(CommunityComposer, { kind: 'suggestion', nativeAvailable: true, nativeEnabled: state.enabled, signedIn: state.signedIn, userId: state.userId, onIdentityObserved: observed })),
  h('section', { 'data-kind': 'proposal' }, h(CommunityComposer, { kind: 'proposal', nativeAvailable: true, nativeEnabled: state.enabled, signedIn: state.signedIn, userId: state.userId, onIdentityObserved: observed })),
]) }).mount('#app')
`,
)
file(
  'index.html',
  '<!doctype html><html lang="es"><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div id="app"></div><script type="module" src="/src/main.ts"></script></body></html>',
)
file('package.json', '{"type":"module"}')
file(
  'vite.config.mjs',
  `import { defineConfig } from 'vite'; import vue from '@vitejs/plugin-vue'; export default defineConfig({plugins:[vue()],cacheDir:${JSON.stringify(join(temporary, 'cache'))},server:{host:'127.0.0.1',port:${port},strictPort:true,fs:{allow:[${JSON.stringify(temporary)},${JSON.stringify(realpathSync(join(root, 'node_modules')))}]}}})`,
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
const pause = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds))
const row = (section, name) =>
  section.locator('.native-board__private .native-board__list > li').filter({ hasText: name })
const make = (id, kind, title, state = 'draft') => ({
  id,
  kind,
  title,
  body: `FICTICIO · Texto original ${title}`,
  links: [],
  state,
  github_issue_url: null,
  published_at: null,
  updated_at: '2026-12-09T10:00:00Z',
  created_at: '2026-12-09T10:00:00Z',
  submitted_at: null,
  withdrawn_at: null,
})
const rows = {
  A: [
    make('a-s', 'suggestion', 'FICTICIA · Sugerencia A'),
    make('a-p', 'proposal', 'FICTICIA · Propuesta A'),
    make('a-submitted', 'suggestion', 'FICTICIA · En revisión A', 'submitted'),
  ],
  B: [
    make('b-s', 'suggestion', 'FICTICIA · Sugerencia B'),
    make('b-p', 'proposal', 'FICTICIA · Propuesta B'),
  ],
}
const json = (route, body, status = 200) =>
  route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
async function ready() {
  for (let attempt = 0; attempt < 100; attempt++) {
    if (server.exitCode !== null) throw new Error(`Vite exited: ${serverLog}`)
    try {
      if ((await fetch(origin)).ok) return
    } catch {
      /* Starting. */
    }
    await pause(100)
  }
  throw new Error(`Vite did not start: ${serverLog}`)
}
async function run(name, exercise, viewport = { width: 1280, height: 800 }) {
  const control = {
    user: 'A',
    rows: structuredClone(rows),
    failMeOnce: false,
    failOwnOnce: false,
    denyOwnOnce: false,
    ownCalls: 0,
    meCalls: 0,
    mutations: 0,
  }
  const page = await browser.newPage({ viewport })
  page.setDefaultTimeout(8000)
  const errors = []
  page.on('pageerror', (error) => errors.push(error.message))
  await page.route('**/api/v1/**', (route) => {
    const url = new URL(route.request().url())
    const path = url.pathname
    if (path === '/api/v1/proposals/')
      return json(route, { count: 0, next: null, previous: null, results: [] })
    if (path === '/api/v1/me/proposals/') {
      control.ownCalls++
      if (control.failOwnOnce) {
        control.failOwnOnce = false
        return json(route, { detail: 'FICTICIO indisponible' }, 503)
      }
      if (control.denyOwnOnce) {
        control.denyOwnOnce = false
        return json(route, { detail: 'FICTICIO denegado' }, 403)
      }
      const kind = url.searchParams.get('kind')
      const own = control.rows[control.user].filter((item) => item.kind === kind)
      return json(route, { count: own.length, next: null, previous: null, results: own })
    }
    if (path === '/api/v1/auth/csrf/') return json(route, { csrfToken: 'FICTICIO' })
    if (
      path === '/api/v1/me/proposals/a-submitted/withdraw/' &&
      route.request().method() === 'POST'
    ) {
      assert.equal(route.request().headers()['x-csrftoken'], 'FICTICIO')
      control.mutations++
      const item = control.rows.A.find((row) => row.id === 'a-submitted')
      item.state = 'withdrawn'
      return json(route, item)
    }
    if (path === '/api/v1/auth/me/') {
      control.meCalls++
      if (control.failMeOnce) {
        control.failMeOnce = false
        return json(route, { detail: 'FICTICIO indisponible' }, 503)
      }
      return json(route, { id: control.user })
    }
    return json(route, { detail: 'FICTICIO endpoint inesperado' }, 404)
  })
  try {
    await page.goto(origin, { waitUntil: 'domcontentloaded' })
    await page.getByText('FICTICIA · Sugerencia A', { exact: true }).waitFor()
    await exercise(page, control)
    assert.deepEqual(errors, [], `${name}: JavaScript errors`)
    results.push({ name, passed: true, viewport })
  } catch (error) {
    console.error(
      JSON.stringify({
        name,
        errors,
        text: (
          await page
            .locator('main')
            .innerText()
            .catch(() => '')
        ).slice(-1400),
        serverLog: serverLog.slice(-1800),
      }),
    )
    throw error
  } finally {
    await page.close()
  }
}
try {
  browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
    args: ['--no-sandbox'],
  })
  await ready()
  const collab = readFileSync(join(root, 'src/components/CollaboratePage.vue'), 'utf8')
  assert.equal((collab.match(/@identity-observed="identityObserved"/g) || []).length, 2)
  await run(
    'cookie-B-refresh-with-unchanged-props-clears-A-and-parent-creation',
    async (page, control) => {
      const suggestion = page.locator('[data-kind="suggestion"]')
      const proposal = page.locator('[data-kind="proposal"]')
      await proposal.locator('#proposal-title').fill('FICTICIA · Creación privada A')
      await row(suggestion, 'FICTICIA · Sugerencia A')
        .getByRole('button', { name: 'Editar borrador' })
        .click()
      await suggestion.locator('#suggestion-native-body').fill('FICTICIO · Edición privada A')
      control.user = 'B' // Browser cookie/session changed; userId and signedIn props remain A/true.
      await suggestion.getByRole('button', { name: 'Actualizar mis aportaciones' }).click()
      await page.getByText('FICTICIA · Sugerencia B', { exact: true }).waitFor()
      assert.equal(await suggestion.locator('#suggestion-native-body').count(), 0)
      assert.equal(await proposal.locator('#proposal-title').inputValue(), '')
      assert.equal(await page.evaluate(() => window.observedIds.join(',')), 'B')
      assert.equal((await page.locator('main').innerText()).includes('Edición privada A'), false)
      assert.ok(control.meCalls >= 2)
    },
  )
  await run('recoverable-auth-check-error-keeps-unsaved-editor', async (page, control) => {
    const suggestion = page.locator('[data-kind="suggestion"]')
    await row(suggestion, 'FICTICIA · Sugerencia A')
      .getByRole('button', { name: 'Editar borrador' })
      .click()
    await suggestion.locator('#suggestion-native-body').fill('FICTICIO · Sin guardar')
    control.failMeOnce = true
    await suggestion.getByRole('button', { name: 'Actualizar mis aportaciones' }).click()
    await suggestion.getByRole('button', { name: 'Reintentar consulta privada' }).waitFor()
    assert.equal(
      await suggestion.locator('#suggestion-native-body').inputValue(),
      'FICTICIO · Sin guardar',
    )
    await suggestion.getByRole('button', { name: 'Reintentar consulta privada' }).click()
    await row(suggestion, 'FICTICIA · Sugerencia A').waitFor()
    assert.equal(
      await suggestion.locator('#suggestion-native-body').inputValue(),
      'FICTICIO · Sin guardar',
    )
    assert.equal(await page.evaluate(() => window.observedIds.length), 0)
  })
  await run('private-403-clears-editor-and-confirmation', async (page, control) => {
    const suggestion = page.locator('[data-kind="suggestion"]')
    await row(suggestion, 'FICTICIA · Sugerencia A')
      .getByRole('button', { name: 'Editar borrador' })
      .click()
    await suggestion.locator('#suggestion-native-body').fill('FICTICIO · Texto A')
    control.denyOwnOnce = true
    await suggestion.getByRole('button', { name: 'Actualizar mis aportaciones' }).click()
    await suggestion.getByRole('button', { name: 'Reintentar consulta privada' }).waitFor()
    assert.equal(await suggestion.locator('#suggestion-native-body').count(), 0)
    assert.equal(await row(suggestion, 'FICTICIA · Sugerencia A').count(), 0)
    assert.equal(await suggestion.getByRole('dialog').count(), 0)
  })
  await run('flag-off-still-allows-withdrawal', async (page, control) => {
    const suggestion = page.locator('[data-kind="suggestion"]')
    await page.evaluate(() => window.setFixtureEnabled(false))
    await row(suggestion, 'FICTICIA · En revisión A')
      .getByRole('button', { name: 'Retirar aportación' })
      .click()
    await suggestion.getByRole('dialog').getByRole('button', { name: 'Confirmar retirada' }).click()
    await suggestion.getByText('Propuesta retirada de la consulta pública.').waitFor()
    assert.equal(control.mutations, 1)
    assert.equal(control.rows.A.find((item) => item.id === 'a-submitted').state, 'withdrawn')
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
        async (page) => {
          await page.evaluate((value) => {
            document.documentElement.dataset.theme = value
          }, theme)
          const horizontal = await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth + 1,
          )
          assert.equal(horizontal, true)
          if (evidenceDir)
            await page.screenshot({
              path: join(evidenceDir, `native-proposals-${width}-${theme}.png`),
              fullPage: true,
            })
        },
        { width, height },
      )
    }
  }
  console.log(
    JSON.stringify(
      { result: 'PASS', baseline: process.env.BASELINE === '1', cases: results },
      null,
      2,
    ),
  )
} finally {
  await browser?.close()
  server.kill('SIGTERM')
  rmSync(temporary, { recursive: true, force: true })
}
