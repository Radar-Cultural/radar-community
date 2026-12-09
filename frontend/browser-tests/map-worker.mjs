// Optional browser regression for the Vite development worker boundary; outside CI/npm test.
// From frontend/: node browser-tests/map-worker.mjs
// If Playwright is not installed here, set RADAR_PLAYWRIGHT_MODULE to its absolute index.mjs.
// RADAR_CHROMIUM_PATH selects a Chromium binary; RADAR_FRONTEND_ROOT selects another
// frontend checkout (for example, an extracted base commit). The script uses that
// checkout's real Vite config, CulturalMap.vue, MapLibre SDK, worker and GeoJSON cluster.
// Only the external OSM raster tiles are replaced by a one-pixel PNG test double.
// RADAR_WORKER_EVIDENCE_PATH optionally selects the JSON result path.

import assert from 'node:assert/strict'
import { Buffer } from 'node:buffer'
import console from 'node:console'
import { existsSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { isAbsolute, join, resolve } from 'node:path'
import { tmpdir } from 'node:os'
import process from 'node:process'
import { URL, fileURLToPath, pathToFileURL } from 'node:url'

const frontend = resolve(
  process.env.RADAR_FRONTEND_ROOT || join(fileURLToPath(new URL('.', import.meta.url)), '..'),
)
const viteEntry = join(frontend, 'node_modules/vite/dist/node/index.js')
const evidencePath = resolve(
  process.env.RADAR_WORKER_EVIDENCE_PATH ||
    join(tmpdir(), `radar-map-worker-${Date.now()}-${process.pid}.json`),
)
assert.ok(existsSync(viteEntry), 'Vite must be installed in RADAR_FRONTEND_ROOT/node_modules')
const dependencies = realpathSync(join(frontend, 'node_modules'))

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

function safeUrl(raw) {
  const url = new URL(raw)
  return `${url.origin}/${url.pathname.split('/').filter(Boolean).at(-1) || ''}${url.search}`
}

const fixtureId = 'virtual:radar-worker-regression'
const fixturePlugin = {
  name: 'radar-worker-regression',
  resolveId(id) {
    if (id === fixtureId) return `\0${fixtureId}`
  },
  load(id) {
    if (id !== `\0${fixtureId}`) return
    return `
      import { createApp } from 'vue'
      import CulturalMap from '/src/components/CulturalMap.vue'
      import '/src/styles/base.css'
      window.__mapErrors = []
      createApp(CulturalMap, {
        center: { lat: 19.04, lon: -98.20 },
        zoom: 10,
        showOrigin: false,
        points: [
          { id: 'a', lat: 19.04, lon: -98.20, label: 'Evento A' },
          { id: 'b', lat: 19.04, lon: -98.20, label: 'Evento B' },
        ],
        onError: (message) => window.__mapErrors.push(message),
      }).mount('#app')
    `
  },
  configureServer(server) {
    server.middlewares.use(async (req, res, next) => {
      if (req.url?.split('?')[0] !== '/__worker_fixture.html') return next()
      const html = `<!doctype html><html lang="es"><head><meta charset="utf-8"><style>
        html, body, #app { margin: 0; width: 100%; height: 100%; }
        .cultural-map { width: 700px; height: 500px; }
        .cultural-map__canvas { width: 100%; height: 100%; }
      </style></head><body><div id="app"></div>
        <script type="module">import '${fixtureId}'</script>
      </body></html>`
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
const originalTileUrl = process.env.VITE_MAP_TILE_URL
const cacheDir = mkdtempSync(join(tmpdir(), 'radar-worker-vite-'))
const evidence = {
  fixture: 'CulturalMap.vue + real MapLibre worker and GeoJSON cluster',
  tileDouble: 'OSM raster: 1px PNG',
}
let server
let browser
let saved = false

function saveEvidence() {
  writeFileSync(evidencePath, JSON.stringify(evidence, null, 2))
  saved = true
  console.log(`Worker evidence: ${evidencePath}`)
}

try {
  process.chdir(frontend)
  process.env.VITE_MAP_TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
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
    },
  })
  await server.listen()
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`
  browser = await chromium.launch({
    ...(process.env.RADAR_CHROMIUM_PATH ? { executablePath: process.env.RADAR_CHROMIUM_PATH } : {}),
    args: ['--enable-webgl', '--use-gl=angle', '--use-angle=swiftshader'],
  })
  const context = await browser.newContext({ viewport: { width: 800, height: 600 } })
  const workers = []
  const errors = []
  const consoleErrors = []
  const failedRequests = []
  const httpErrors = []
  const workerResponses = []
  const tinyPng = Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y6j8f8AAAAASUVORK5CYII=',
    'base64',
  )
  await context.route('**/*', (route) => {
    const url = new URL(route.request().url())
    if (
      url.origin === origin &&
      url.pathname.endsWith('.woff2') &&
      url.pathname.startsWith('/@fs/')
    ) {
      const fontPath = globalThis.decodeURIComponent(url.pathname.slice('/@fs'.length))
      if (fontPath.startsWith(`${dependencies}/`) && existsSync(fontPath))
        return route.fulfill({ status: 200, contentType: 'font/woff2', path: fontPath })
    }
    if (url.origin === origin) return route.continue()
    if (url.hostname === 'tile.openstreetmap.org')
      return route.fulfill({ status: 200, contentType: 'image/png', body: tinyPng })
    return route.abort()
  })
  const page = await context.newPage()
  page.on('worker', (worker) => workers.push(worker.url()))
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error') consoleErrors.push(message.text())
  })
  page.on('requestfailed', (request) =>
    failedRequests.push([safeUrl(request.url()), request.failure()?.errorText]),
  )
  page.on('response', (response) => {
    if (response.status() >= 400) httpErrors.push([response.status(), safeUrl(response.url())])
    if (response.url().includes('maplibre-gl-worker.mjs?worker_file'))
      workerResponses.push({
        status: response.status(),
        type: response.headers()['content-type'],
        url: safeUrl(response.url()),
      })
  })
  await page.goto(`${origin}/__worker_fixture.html`, { waitUntil: 'domcontentloaded' })
  const shell = page.locator('.cultural-map')
  await shell.waitFor({ timeout: 15000 })
  await page
    .waitForFunction(
      () => {
        const shell = globalThis.document.querySelector('.cultural-map')
        return (
          shell?.dataset.renderer === '2d' ||
          (shell?.dataset.renderer === 'webgl' &&
            shell?.dataset.ready === 'true' &&
            shell.querySelector('.cultural-map__cluster'))
        )
      },
      null,
      { timeout: 15000 },
    )
    .catch((error) => {
      if (error.name !== 'TimeoutError') throw error
    })
  const renderer = await shell.getAttribute('data-renderer')
  const ready = await shell.getAttribute('data-ready')
  const cluster = page.locator('.cultural-map__cluster')
  const clusterCount = await cluster.count()
  const outcome =
    renderer === '2d'
      ? 'fallback'
      : renderer === 'webgl' && ready === 'true' && clusterCount
        ? 'cluster'
        : 'timeout'
  const groupButtons = []
  if (outcome === 'cluster') {
    await cluster.first().click()
    await page.locator('.cultural-map__group li button').first().waitFor({ timeout: 5000 })
    groupButtons.push(
      ...(await page.locator('.cultural-map__group li button').allTextContents()).map((text) =>
        text.replace(/\s*↗\s*$/, '').trim(),
      ),
    )
  }
  Object.assign(evidence, {
    outcome,
    renderer,
    ready,
    workers: workers.map(safeUrl),
    workerResponses,
    webgl2: await page.evaluate(() =>
      Boolean(globalThis.document.createElement('canvas').getContext('webgl2')),
    ),
    clusterCount,
    groupButtons,
    errors,
    consoleErrors,
    failedRequests,
    httpErrors,
    mapErrors: await page.evaluate(() => globalThis.window.__mapErrors || []),
  })
  saveEvidence()
  assert.equal(outcome, 'cluster', 'the real MapLibre GeoJSON cluster did not render')
  assert.equal(renderer, 'webgl')
  assert.equal(ready, 'true')
  assert.ok(
    workers.some((url) => url.startsWith(`${origin}/`)),
    'MapLibre did not start a local worker',
  )
  assert.ok(
    workerResponses.some((response) => response.status === 200 && /javascript/.test(response.type)),
  )
  assert.deepEqual(errors, [])
  assert.deepEqual(consoleErrors, [])
  assert.deepEqual(failedRequests, [])
  assert.deepEqual(httpErrors, [])
  assert.deepEqual(groupButtons.sort(), ['Evento A', 'Evento B'])
} catch (error) {
  if (!saved) {
    evidence.failure = error instanceof Error ? error.message : String(error)
    saveEvidence()
  }
  throw error
} finally {
  try {
    await browser?.close()
  } finally {
    await server?.close()
    rmSync(cacheDir, { recursive: true, force: true })
    process.chdir(originalCwd)
    if (originalTileUrl === undefined) delete process.env.VITE_MAP_TILE_URL
    else process.env.VITE_MAP_TILE_URL = originalTileUrl
  }
}
