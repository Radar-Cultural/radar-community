import { test } from 'node:test'
import assert from 'node:assert/strict'
import { register } from 'node:module'

register('./vue-loader.mjs', import.meta.url)
const [{ createSSRApp }, { renderToString }] = await Promise.all([
  import('vue'),
  import('vue/server-renderer'),
])
globalThis.document = { cookie: '' }
const { default: MapFallback } = await import('../src/components/MapFallback.vue')

const point = {
  id: 'event-1',
  lat: 19.04,
  lon: -98.2,
  label: 'FICTICIO <Evento> & programa',
}

async function markup(interactiveMarkers, points = [point]) {
  return renderToString(
    createSSRApp(MapFallback, {
      points,
      center: { lat: 19.04, lon: -98.2 },
      radiusKm: 0,
      zoom: 12,
      fitPoints: false,
      showOrigin: true,
      connectOrigin: false,
      picking: false,
      busy: false,
      selectedId: 'event-1',
      interactiveMarkers,
    }),
  )
}

test('readonly 2D map exposes event and origin as named images without button state', async () => {
  const html = await markup(false)
  const eventPin = html.match(/<span[^>]*class="[^"]*cultural-map__pin[^"]*"[^>]*>/)?.[0]
  const origin = html.match(/<span[^>]*class="[^"]*cultural-map__fallback-origin[^"]*"[^>]*>/)?.[0]
  assert.ok(eventPin, html)
  assert.ok(origin, html)
  for (const element of [eventPin, origin]) {
    assert.match(element, /role="img"/)
    assert.doesNotMatch(element, /aria-pressed|tabindex|type="button"/)
  }
  assert.match(eventPin, /aria-label="FICTICIO &lt;Evento&gt; &amp; programa"/)
  assert.match(origin, /aria-label="Tu ubicación"/)
  assert.doesNotMatch(html, /<button[^>]*class="[^"]*cultural-map__pin/)
  assert.doesNotMatch(html, /<button[^>]*class="[^"]*cultural-map__fallback-origin/)
})

test('interactive 2D map keeps selectable pin, pressed state and origin button', async () => {
  const html = await markup(true)
  const eventPin = html.match(/<button[^>]*class="[^"]*cultural-map__pin[^"]*"[^>]*>/)?.[0]
  const origin = html.match(
    /<button[^>]*class="[^"]*cultural-map__fallback-origin[^"]*"[^>]*>/,
  )?.[0]
  assert.ok(eventPin, html)
  assert.ok(origin, html)
  assert.match(eventPin, /aria-pressed="true"/)
  assert.match(eventPin, /aria-label="FICTICIO &lt;Evento&gt; &amp; programa"/)
  assert.match(origin, /type="button"/)
  assert.doesNotMatch(eventPin, /role="img"/)
})

test('co-located readonly points are a named image, not a group action', async () => {
  const html = await markup(false, [point, { ...point, id: 'event-2', label: 'Segundo evento' }])
  const pin = html.match(/<span[^>]*class="[^"]*cultural-map__pin[^"]*"[^>]*>/)?.[0]
  assert.ok(pin, html)
  assert.match(pin, /role="img"/)
  assert.match(pin, /aria-label="Eventos de esta zona: 2"/)
  assert.doesNotMatch(pin, /aria-pressed|tabindex/)
})
