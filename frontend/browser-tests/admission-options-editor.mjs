#!/usr/bin/env node
/* global URL, document, fetch, innerWidth, localStorage, process, setTimeout, structuredClone */
/** Real Vue form and API client with a fictitious, intercepted HTTP contract. */
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const frontend = resolve(fileURLToPath(new URL('..', import.meta.url)))
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright')
const { admissionEntries, emptyAdmissionEntry, serializeAdmissions } =
  await import('../src/components/admissionOptions.ts')
const temp = await mkdtemp(join(tmpdir(), 'radar-admission-editor-'))
const evidence = process.env.EVIDENCE_DIR || join(tmpdir(), 'radar-admission-editor-evidence')
const baselineSource = process.env.ADMISSION_BASELINE_SOURCE || ''
await mkdir(evidence, { recursive: true })

const originalOptions = [
  {
    name: 'General FICTICIA',
    price: '12.500001',
    price_currency: 'EUR',
    url: 'https://example.test/entrada-general',
    availability: 'InStock',
  },
  {
    name: 'Reducida FICTICIA',
    price: '6.250000',
    price_currency: 'EUR',
    availability: 'LimitedAvailability',
  },
]
const baselineOptions = originalOptions.map((option) => ({
  ...option,
  price: option.price === '12.500001' ? '12.50' : '6.25',
}))
const fixtureEvent = {
  id: 'fixture-event',
  slug: 'fixture-event',
  publication_status: 'draft',
  event_kind: 'occurrence',
  parent_id: null,
  publisher_id: null,
  organizer_id: null,
  contribution_role: 'organizer',
  external_organizer_name: 'Organización FICTICIA',
  title: 'Evento FICTICIO',
  summary: 'Resumen FICTICIO',
  description: 'Descripción FICTICIA para prueba local.',
  starts_at: '2027-06-01T18:00:00+02:00',
  ends_at: '2027-06-01T19:00:00+02:00',
  time_zone: 'Europe/Paris',
  attendance_mode: 'OnlineEventAttendanceMode',
  online_url: 'https://example.test/directo',
  source_url: 'https://example.test/fuente',
  admission_type: 'paid',
  admission_options: originalOptions,
  category_ids: [],
  language_code: 'es',
  accessibility: '',
  location_details: '',
  place: null,
}
const fakeUser = {
  id: 'fixture-user',
  username: 'fixture-user',
  email: 'fixture@example.test',
  public_name: 'FICTICIA',
  account_type: 'person',
  is_organizer: true,
  email_verified: true,
}

function helperContract() {
  const source = structuredClone(originalOptions)
  const entries = admissionEntries(source)
  assert.equal(entries.length, 2)
  assert.notEqual(entries[0].key, entries[1].key)
  assert.deepEqual(serializeAdmissions(entries), originalOptions)
  assert.deepEqual(source, originalOptions, 'hydration does not mutate API data')
  const empty = emptyAdmissionEntry()
  assert.deepEqual(serializeAdmissions([empty]), [{ name: '', price: '', price_currency: '' }])
  const mixed = admissionEntries([{ name: '  FICTICIA  ', price: 0.000001, price_currency: 'mxn' }])
  assert.deepEqual(serializeAdmissions(mixed), [
    { name: 'FICTICIA', price: '0.000001', price_currency: 'MXN' },
  ])
  assert.equal(JSON.stringify(serializeAdmissions(entries)).includes('key'), false)
}

async function availablePort() {
  const server = createServer()
  await new Promise((accept, reject) => server.once('error', reject).listen(0, '127.0.0.1', accept))
  const port = server.address().port
  await new Promise((accept) => server.close(accept))
  return port
}

const port = await availablePort()
const site = `http://127.0.0.1:${port}`
const config = join(temp, 'vite.config.mjs')
const pluginVue = resolve(frontend, 'node_modules/@vitejs/plugin-vue/dist/index.mjs')
await writeFile(
  config,
  `import vue from ${JSON.stringify(pluginVue)}\nimport { readFileSync } from 'node:fs'\nconst baseline = ${JSON.stringify(baselineSource)}\nconst baselinePlugin = { name: 'admission-baseline', enforce: 'pre', transform(_code, id) { if (baseline && id.endsWith('/src/components/ContributePage.vue')) return readFileSync(baseline, 'utf8') } }\nexport default { root: ${JSON.stringify(frontend)}, cacheDir: ${JSON.stringify(join(temp, 'vite-cache'))}, plugins: [baselinePlugin, vue()], server: { host: '127.0.0.1', port: ${port}, strictPort: true } }\n`,
)
const vite = spawn(resolve(frontend, 'node_modules/.bin/vite'), ['--config', config], {
  cwd: frontend,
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
      const response = await fetch(`${site}/publicar/`)
      if (response.ok) return
    } catch {
      /* Vite is starting. */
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
    event: structuredClone(fixtureEvent),
    patches: [],
    calls: [],
    failNextPatch: false,
    pauseNextPatch: false,
    releasePatch: null,
  }
  if (options.baseline) state.event.admission_options = baselineOptions
  if (options.initialOptions) state.event.admission_options = options.initialOptions
  if (options.initialAdmissionType) state.event.admission_type = options.initialAdmissionType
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
  await page.route('**/api/v1/**', async (route) => {
    const request = route.request()
    const path = new URL(request.url()).pathname.slice('/api/v1'.length)
    state.calls.push(`${request.method()} ${path}`)
    if (path === '/auth/capabilities/') return json(route, { contributions_enabled: true })
    if (path === '/auth/me/') return json(route, fakeUser)
    if (path === '/auth/csrf/') return json(route, { csrfToken: 'fixture-only' })
    if (path === '/me/organizations/')
      return json(route, { count: 0, next: null, previous: null, results: [] })
    if (path === '/me/events/' && request.method() === 'GET')
      return json(route, { count: 1, next: null, previous: null, results: [state.event] })
    if (path === '/categories/')
      return json(route, { count: 0, next: null, previous: null, results: [] })
    if (path === '/me/events/fixture-event/' && request.method() === 'PATCH') {
      assert.equal(request.headers()['x-csrftoken'], 'fixture-only')
      const payload = request.postDataJSON()
      state.patches.push(payload)
      if (state.pauseNextPatch) {
        state.pauseNextPatch = false
        await new Promise((accept) => {
          state.releasePatch = accept
        })
      }
      if (state.failNextPatch) {
        state.failNextPatch = false
        return json(route, { detail: 'Fallo recuperable ficticio' }, 503)
      }
      state.event = { ...state.event, ...payload }
      return json(route, state.event)
    }
    return json(route, { detail: 'Ruta fuera del fixture' }, 503)
  })
  await page.goto(`${site}/publicar/`, { waitUntil: 'domcontentloaded' })
  await page.getByRole('button', { name: 'Editar borrador' }).waitFor()
  await page.getByRole('button', { name: 'Editar borrador' }).click()
  if (!options.baseline && state.event.admission_type === 'paid')
    await page.locator('.admission-editor__entry').first().waitFor()
  return { name, state, context, page, errors }
}

async function finish(fixture) {
  assert.deepEqual(fixture.errors, [], `${fixture.name}: JS errors`)
  await fixture.context.close()
  results.push({ case: fixture.name, pass: true })
}

try {
  helperContract()
  await waitForVite()
  browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CHROMIUM_PATH || undefined,
    args: ['--no-sandbox'],
  })

  if (baselineSource) {
    const baseline = await fixturePage('original-form-red', { baseline: true })
    await baseline.page.locator('#draft-title').fill('Título FICTICIO corregido')
    await baseline.page.getByRole('button', { name: 'Guardar cambios' }).click()
    await baseline.page.getByText('Borrador guardado.', { exact: false }).waitFor()
    assert.deepEqual(baseline.state.patches[0].admission_options, baselineOptions)
    await finish(baseline)
  }

  const preserve = await fixturePage('title-only-preserves-options')
  assert.equal(await preserve.page.locator('.admission-editor__entry').count(), 2)
  assert.equal(
    await preserve.page
      .locator('.admission-editor__entry')
      .first()
      .locator('details')
      .getAttribute('open'),
    '',
  )
  await preserve.page.locator('#draft-title').fill('Título FICTICIO corregido')
  await preserve.page.getByRole('button', { name: 'Guardar cambios' }).click()
  await preserve.page.getByText('Borrador guardado.', { exact: false }).waitFor()
  assert.equal(preserve.state.patches.length, 1)
  assert.deepEqual(preserve.state.patches[0].admission_options, originalOptions)
  await preserve.page.getByRole('button', { name: 'Editar borrador' }).click()
  assert.equal(await preserve.page.locator('.admission-editor__entry').count(), 2)
  await finish(preserve)

  const edit = await fixturePage('add-remove-undo-metadata-and-retry')
  await edit.page.locator('#draft-admission').selectOption('free')
  assert.equal(await edit.page.locator('.admission-editor__entry').count(), 0)
  await edit.page.locator('#draft-admission').selectOption('paid')
  assert.equal(await edit.page.locator('.admission-editor__entry').count(), 2)
  await edit.page.getByRole('button', { name: 'Añadir tarifa' }).click()
  assert.equal(await edit.page.locator('.admission-editor__entry').count(), 3)
  const added = edit.page.locator('.admission-editor__entry').nth(2)
  assert.equal(
    await added
      .locator('input')
      .first()
      .evaluate((input) => input === document.activeElement),
    true,
    'add focuses name',
  )
  await added.locator('input').nth(0).fill('Nueva FICTICIA')
  await added.locator('input').nth(1).fill('0.000001')
  await added.locator('input').nth(2).fill('mxn')
  await added.locator('summary').click()
  await added.locator('input[type="url"]').fill('https://example.test/nueva')
  await added.locator('select').selectOption('SoldOut')
  await edit.page.getByRole('button', { name: 'Quitar tarifa 2' }).click()
  assert.equal(await edit.page.locator('.admission-editor__entry').count(), 2)
  assert.equal(
    await edit.page
      .getByRole('button', { name: 'Deshacer eliminación' })
      .evaluate((button) => button === document.activeElement),
    true,
    'remove focuses undo',
  )
  await edit.page
    .locator('.admission-editor__entry')
    .first()
    .locator('input')
    .first()
    .fill('Cambio temporal FICTICIO')
  await edit.page
    .locator('.admission-editor__entry')
    .first()
    .locator('input')
    .first()
    .fill('General FICTICIA')
  await edit.page.getByRole('button', { name: 'Deshacer eliminación' }).click()
  assert.equal(await edit.page.locator('.admission-editor__entry').count(), 3)
  assert.equal(
    await edit.page
      .locator('.admission-editor__entry')
      .nth(1)
      .locator('input')
      .first()
      .evaluate((input) => input === document.activeElement),
    true,
    'undo restores focus',
  )
  edit.state.failNextPatch = true
  await edit.page.getByRole('button', { name: 'Guardar cambios' }).click()
  await edit.page.getByRole('alert').last().waitFor()
  assert.equal(
    await edit.page.locator('.admission-editor__entry').count(),
    3,
    'recoverable error retains editor',
  )
  await edit.page.getByRole('button', { name: 'Guardar cambios' }).click()
  await edit.page.getByText('Borrador guardado.', { exact: false }).waitFor()
  assert.equal(edit.state.patches.length, 2)
  assert.deepEqual(edit.state.patches[1].admission_options, [
    ...originalOptions,
    {
      name: 'Nueva FICTICIA',
      price: '0.000001',
      price_currency: 'MXN',
      url: 'https://example.test/nueva',
      availability: 'SoldOut',
    },
  ])
  await finish(edit)

  const free = await fixturePage('existing-free-to-paid-requires-fields', {
    initialAdmissionType: 'free',
    initialOptions: [],
  })
  await free.page.locator('#draft-admission').selectOption('paid')
  assert.equal(await free.page.locator('.admission-editor__entry').count(), 1)
  const firstPaid = free.page.locator('.admission-editor__entry').first()
  assert.equal(await firstPaid.locator('input').nth(0).inputValue(), '')
  assert.equal(await firstPaid.locator('input').nth(1).inputValue(), '')
  assert.equal(await firstPaid.locator('input').nth(2).inputValue(), '')
  await free.page.getByRole('button', { name: 'Guardar cambios' }).click()
  assert.equal(free.state.patches.length, 0, 'required fields prevent an empty paid option')
  await firstPaid.locator('input').nth(0).fill('Nueva tarifa FICTICIA')
  await firstPaid.locator('input').nth(1).fill('0.000001')
  await firstPaid.locator('input').nth(2).fill('eur')
  await free.page.getByRole('button', { name: 'Guardar cambios' }).click()
  await free.page.getByText('Borrador guardado.', { exact: false }).waitFor()
  assert.deepEqual(free.state.patches[0].admission_options, [
    { name: 'Nueva tarifa FICTICIA', price: '0.000001', price_currency: 'EUR' },
  ])
  await finish(free)

  const limit = await fixturePage('limit-20', {
    initialOptions: Array.from({ length: 20 }, (_item, index) => ({
      name: `Tarifa FICTICIA ${index + 1}`,
      price: '1',
      price_currency: 'EUR',
    })),
  })
  assert.equal(await limit.page.locator('.admission-editor__entry').count(), 20)
  assert.equal(await limit.page.getByRole('button', { name: 'Añadir tarifa' }).isDisabled(), true)
  await finish(limit)

  const busy = await fixturePage('disabled-while-saving')
  busy.state.pauseNextPatch = true
  const pendingPatch = busy.page.waitForRequest(
    (request) =>
      request.url().includes('/me/events/fixture-event/') && request.method() === 'PATCH',
  )
  await busy.page.getByRole('button', { name: 'Guardar cambios' }).click()
  await pendingPatch
  assert.equal(await busy.page.getByRole('button', { name: 'Añadir tarifa' }).isDisabled(), true)
  assert.equal(await busy.page.locator('.admission-editor__entry input').first().isDisabled(), true)
  busy.state.releasePatch()
  await busy.page.getByText('Borrador guardado.', { exact: false }).waitFor()
  await finish(busy)

  for (const width of [1440, 768, 390])
    for (const theme of ['light', 'dark']) {
      const name = `responsive-${width}-${theme}`
      const fixture = await fixturePage(name, {
        viewport: { width, height: width === 1440 ? 900 : width === 768 ? 1024 : 844 },
        theme,
      })
      assert.equal(
        await fixture.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
        true,
        `${name} overflow`,
      )
      await fixture.page
        .locator('.admission-editor')
        .screenshot({ path: join(evidence, `${name}.png`) })
      await finish(fixture)
    }

  const keyboard = await fixturePage('keyboard-320', { viewport: { width: 320, height: 768 } })
  assert.equal(
    await keyboard.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
    true,
    '320 overflow',
  )
  await keyboard.page.getByRole('button', { name: 'Añadir tarifa' }).focus()
  await keyboard.page.keyboard.press('Enter')
  assert.equal(await keyboard.page.locator('.admission-editor__entry').count(), 3)
  await finish(keyboard)

  const report = {
    passed: results.length,
    results,
    fixture: 'FICTICIA, API intercepted, no real accounts/events',
    limitation: 'Other event fields, including date seconds, are outside this tariff contract',
  }
  await writeFile(join(evidence, 'report.json'), `${JSON.stringify(report, null, 2)}\n`)
  process.stdout.write(`${JSON.stringify({ passed: results.length, evidence }, null, 2)}\n`)
} finally {
  await browser?.close()
  if (vite.exitCode === null) {
    vite.kill('SIGTERM')
    await new Promise((accept) => vite.once('exit', accept))
  }
  await rm(temp, { recursive: true, force: true })
}
