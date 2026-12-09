<script setup lang="ts">
// Vue adaptation of mapcn's viewport/marker/clustering patterns. Original mapcn:
// Copyright (c) 2025 Anmoldeep Singh, MIT. https://github.com/AnmolSaini16/mapcn
// Native MapLibre; no React code or dependencies.
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { t } from '../i18n'
import type { GeoJSONSource, Map as LibreMap, MapMouseEvent, Marker } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { useTheme } from '../composables/useTheme'
import { coordinateBounds, nearLongitude, radiusRing, screenGroups } from '../map/geometry'
import MapFallback from './MapFallback.vue'
import MapRadius from './MapRadius.vue'
export interface MapPoint {
  id: string
  lat: number
  lon: number
  label: string
  demo?: boolean
}
export interface MapCenter {
  lat: number
  lon: number
}
const props = withDefaults(
  defineProps<{
    points: MapPoint[]
    center?: MapCenter | null
    picking?: boolean
    busy?: boolean
    selectedId?: string
    zoom?: number
    label?: string
    fitPoints?: boolean
    showOrigin?: boolean
    connectOrigin?: boolean
    radiusKm?: number
    interactiveMarkers?: boolean
  }>(),
  {
    center: null,
    picking: false,
    busy: false,
    selectedId: '',
    zoom: 10,
    label: 'Mapa interactivo de eventos',
    fitPoints: false,
    showOrigin: true,
    connectOrigin: false,
    radiusKm: 0,
    interactiveMarkers: true,
  },
)
const emit = defineEmits<{
  select: [id: string]
  pick: [point: MapCenter]
  error: [message: string]
}>()
const { theme } = useTheme()
const element = ref<HTMLElement | null>(null),
  shell = ref<HTMLElement | null>(null),
  ready = ref(false),
  fallback = ref(false),
  reduced = ref(false),
  tilesFailed = ref(false),
  fullscreenSupported = ref(false),
  isFullscreen = ref(false)
const fallbackRef = ref<InstanceType<typeof MapFallback> | null>(null),
  options = ref<HTMLDetailsElement | null>(null),
  fallbackReason = ref(''),
  group = ref<MapPoint[]>([]),
  groupPanel = ref<HTMLElement | null>(null)
const ringScreen = ref<Array<{ x: number; y: number }>>([]),
  originScreen = ref({ x: 0, y: 0 })
let lib: typeof import('maplibre-gl') | null = null,
  map: LibreMap | null = null,
  centerMarker: Marker | null = null,
  observer: ResizeObserver | null = null,
  media: MediaQueryList | null = null
let initializationAttempt = 0,
  pointsReady = false
let alive = true,
  renderFrame = 0,
  pendingFocus = false,
  groupTrigger: HTMLElement | null = null,
  initializationTimer: ReturnType<typeof setTimeout> | undefined
interface MarkerModel {
  key: string
  lat: number
  lon: number
  count: number
  ids: string[]
  clusterId?: number
}
interface MarkerEntry {
  marker: Marker
  button: HTMLElement
  model: MarkerModel
}
const markers = new Map<string, MarkerEntry>()
function css(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}
function motionChange() {
  reduced.value = Boolean(
    media?.matches || document.documentElement.hasAttribute('data-reduce-motion'),
  )
  if (reduced.value) map?.stop()
}
function closeOptions() {
  if (!options.value) return
  options.value.open = false
  options.value.querySelector('summary')?.focus()
}
function changeRenderer() {
  closeOptions()
  if (fallback.value) void retryMap()
  else useFallback()
}
function pan(x: number, y: number) {
  if (fallback.value) fallbackRef.value?.pan(x, y)
  else map?.panBy([x, y], { duration: reduced.value ? 0 : 240 })
}
async function showGroup(points: MapPoint[]) {
  if (!props.interactiveMarkers || !points.length) return
  groupTrigger = document.activeElement instanceof HTMLElement ? document.activeElement : null
  group.value = points
  await nextTick()
  groupPanel.value?.querySelector<HTMLButtonElement>('li button')?.focus()
}
function closeGroup() {
  group.value = []
  if (groupTrigger?.isConnected) groupTrigger.focus({ preventScroll: true })
  else shell.value?.querySelector<HTMLButtonElement>('.cultural-map__controls button')?.focus()
}
function selectGroup(id: string) {
  if (!props.interactiveMarkers) return
  closeGroup()
  emit('select', id)
}
function useFallback(
  reason = 'Mapa 2D activo. Puedes moverlo con las flechas y ampliar con los controles.',
) {
  if (fallback.value || !alive) return
  initializationAttempt++
  const hadFocus = !!shell.value?.contains(document.activeElement)
  clearTimeout(initializationTimer)
  cancelAnimationFrame(renderFrame)
  fallbackReason.value = reason
  fallback.value = true
  ready.value = true
  markers.forEach((entry) => entry.marker.remove())
  markers.clear()
  centerMarker?.remove()
  centerMarker = null
  map?.remove()
  map = null
  if (hadFocus) void nextTick(() => fallbackRef.value?.focus())
}
function screenRadius() {
  if (!map || !props.center || !props.radiusKm) {
    ringScreen.value = []
    return
  }
  ringScreen.value = radiusRing(props.center, props.radiusKm).map((p) =>
    map!.project([p.lon, p.lat]),
  )
  originScreen.value = map.project([props.center.lon, props.center.lat])
}
async function activateMarker(entry: MarkerEntry, keyboard: boolean) {
  if (!map || !props.interactiveMarkers) return
  if (entry.model.clusterId !== undefined) {
    try {
      const source = map.getSource('event-points') as GeoJSONSource
      const leaves = await source.getClusterLeaves(entry.model.clusterId, props.points.length, 0)
      if (!alive || !map || !props.interactiveMarkers) return
      const ids = new Set(leaves.map((f) => String(f.properties?.eventId))),
        members = props.points.filter((p) => ids.has(p.id))
      if (!members.length) return
      const samePlace = members.every(
        (p) => Math.abs(p.lat - members[0]!.lat) < 1e-7 && Math.abs(p.lon - members[0]!.lon) < 1e-7,
      )
      const zoom = await source.getClusterExpansionZoom(entry.model.clusterId)
      if (!alive || !map || !props.interactiveMarkers) return
      if (samePlace || zoom >= 15) {
        await showGroup(members)
        return
      }
      pendingFocus = keyboard || document.activeElement === entry.button
      map.easeTo({
        center: [entry.model.lon, entry.model.lat],
        zoom,
        duration: reduced.value ? 0 : 360,
      })
    } catch {
      emit('error', 'No pudimos ampliar el grupo. Puedes abrir sus eventos desde la lista.')
    }
  } else if (entry.model.ids.length > 1)
    await showGroup(props.points.filter((p) => entry.model.ids.includes(p.id)))
  else emit('select', entry.model.ids[0]!)
}
function renderMarkers() {
  if (!map || !lib || !ready.value || !map.getSource('event-points')) return
  if (map.isSourceLoaded('event-points')) {
    pointsReady = true
    clearTimeout(initializationTimer)
  }
  const features = map.querySourceFeatures('event-points'),
    unique = new Set<string>(),
    models: MarkerModel[] = [],
    individuals: Array<MapPoint & { x: number; y: number }> = []
  for (const feature of features) {
    if (feature.geometry.type !== 'Point') continue
    const [rawLon, lat] = feature.geometry.coordinates as [number, number],
      lon = nearLongitude(rawLon, map.getCenter().lng),
      screen = map.project([lon, lat])
    if (
      screen.x < -30 ||
      screen.y < -30 ||
      screen.x > map.getContainer().clientWidth + 30 ||
      screen.y > map.getContainer().clientHeight + 30
    )
      continue
    const p = feature.properties || {},
      clusterId = p.cluster ? Number(p.cluster_id) : undefined,
      key = clusterId === undefined ? `p:${p.eventId}` : `c:${clusterId}`
    if (unique.has(key)) continue
    unique.add(key)
    if (clusterId !== undefined)
      models.push({ key, lat, lon, count: Number(p.point_count), ids: [], clusterId })
    else {
      const point = props.points.find((point) => point.id === String(p.eventId))
      if (point) individuals.push({ ...point, lon, x: screen.x, y: screen.y })
    }
  }
  for (const members of screenGroups(individuals, 44))
    models.push({
      key: `p:${members
        .map((p) => p.id)
        .sort()
        .join(',')}`,
      lat: members.reduce((s, p) => s + p.lat, 0) / members.length,
      lon: members.reduce((s, p) => s + p.lon, 0) / members.length,
      count: members.length,
      ids: members.map((p) => p.id),
    })
  const keep = new Set(models.map((model) => model.key))
  markers.forEach((entry, key) => {
    if (!keep.has(key)) {
      entry.marker.remove()
      markers.delete(key)
    }
  })
  models.forEach((model, index) => {
    let entry = markers.get(model.key)
    if (!entry) {
      const button = document.createElement(props.interactiveMarkers ? 'button' : 'span')
      if (button instanceof HTMLButtonElement) button.type = 'button'
      entry = {
        button,
        model,
        marker: new lib!.Marker({ element: button, anchor: 'center' })
          .setLngLat([model.lon, model.lat])
          .addTo(map!),
      }
      const current = entry
      if (props.interactiveMarkers)
        button.onclick = (event) => {
          event.stopPropagation()
          void activateMarker(current, event.detail === 0)
        }
      markers.set(model.key, entry)
    }
    entry.model = model
    entry.marker.setLngLat([model.lon, model.lat])
    const multi = model.count > 1,
      point = props.points.find((p) => p.id === model.ids[0])
    // Marker owns positioning classes; replacing className moves pins into normal flow.
    entry.button.classList.add('cultural-map__pin')
    entry.button.classList.toggle('cultural-map__cluster', multi)
    entry.button.classList.toggle('cultural-map__marker--static', !props.interactiveMarkers)
    entry.button.dataset.markerKey = model.key
    entry.button.setAttribute(
      'aria-label',
      multi
        ? `${t(props.interactiveMarkers ? 'Ver grupo de eventos' : 'Eventos de esta zona')}: ${model.count}`
        : point?.label || t('Evento cultural'),
    )
    if (props.interactiveMarkers)
      entry.button.setAttribute('aria-pressed', String(model.ids.includes(props.selectedId)))
    else entry.button.setAttribute('role', 'img')
    entry.button.style.setProperty(
      '--pin-animation',
      index < (matchMedia('(max-width:600px)').matches ? 4 : 8) && !props.busy
        ? 'map-pin-pop'
        : 'none',
    )
    if (multi) {
      if (entry.button.textContent !== String(model.count))
        entry.button.textContent = String(model.count)
    } else if (!entry.button.querySelector('.cultural-map__pin-shape')) {
      entry.button.replaceChildren()
      const shape = document.createElement('span')
      shape.className = 'cultural-map__pin-shape'
      const glyph = document.createElement('span')
      glyph.textContent = point?.demo ? 'D' : '•'
      shape.append(glyph)
      shape.setAttribute('aria-hidden', 'true')
      entry.button.append(shape)
    }
  })
  screenRadius()
  if (
    props.interactiveMarkers &&
    pendingFocus &&
    !map.isMoving() &&
    map.isSourceLoaded('event-points')
  ) {
    markers.values().next().value?.button.focus({ preventScroll: true })
    pendingFocus = false
  }
}
function scheduleMarkers() {
  cancelAnimationFrame(renderFrame)
  renderFrame = requestAnimationFrame(renderMarkers)
}
function drawPoints() {
  if (!map || !ready.value) return
  const data = {
    type: 'FeatureCollection' as const,
    features: props.points.map((p) => ({
      type: 'Feature' as const,
      properties: { eventId: p.id },
      geometry: { type: 'Point' as const, coordinates: [p.lon, p.lat] },
    })),
  }
  const source = map.getSource('event-points') as GeoJSONSource | undefined
  if (source) source.setData(data)
  else {
    map.addSource('event-points', {
      type: 'geojson',
      data,
      cluster: true,
      clusterRadius: 50,
      clusterMaxZoom: 14,
    })
    map.addLayer({
      id: 'event-points-data',
      type: 'circle',
      source: 'event-points',
      paint: { 'circle-radius': 1, 'circle-opacity': 0 },
    })
  }
  if (props.fitPoints && !props.center && props.points.length)
    map.fitBounds(coordinateBounds(props.points), { padding: 64, maxZoom: 12, duration: 0 })
  scheduleMarkers()
}
function drawConnection() {
  if (!map || !ready.value) return
  if (map.getLayer('event-connection')) map.removeLayer('event-connection')
  if (map.getSource('event-connection')) map.removeSource('event-connection')
  const target = props.points[0]
  if (!props.connectOrigin || !props.center || !target) return
  map.addSource('event-connection', {
    type: 'geojson',
    data: {
      type: 'Feature',
      properties: {},
      geometry: {
        type: 'LineString',
        coordinates: [
          [props.center.lon, props.center.lat],
          [nearLongitude(target.lon, props.center.lon), target.lat],
        ],
      },
    },
  })
  map.addLayer({
    id: 'event-connection',
    type: 'line',
    source: 'event-connection',
    paint: { 'line-color': css('--accent-ink'), 'line-width': 3, 'line-dasharray': [2, 2] },
  })
}
function updateCenter() {
  if (!map || !lib || !ready.value) return
  if (!props.center) {
    centerMarker?.remove()
    centerMarker = null
    screenRadius()
    if (props.fitPoints && props.points.length)
      map.fitBounds(coordinateBounds(props.points), { padding: 64, maxZoom: 12, duration: 0 })
    else map.easeTo({ center: [0, 22], zoom: 1.6, duration: reduced.value ? 0 : 360 })
    return
  }
  if (props.showOrigin) {
    if (!centerMarker) {
      const node = document.createElement('div')
      node.className = 'cultural-map__origin'
      node.classList.toggle('cultural-map__marker--static', !props.interactiveMarkers)
      node.setAttribute(
        'aria-label',
        t(
          props.interactiveMarkers
            ? 'Punto de búsqueda. Arrastra para cambiarlo; usa las coordenadas como alternativa.'
            : 'Tu ubicación',
        ),
      )
      if (!props.interactiveMarkers) node.setAttribute('role', 'img')
      const dot = document.createElement('span')
      dot.className = 'cultural-map__origin-dot'
      node.append(dot)
      centerMarker = new lib.Marker({ element: node, draggable: props.interactiveMarkers })
        .setLngLat([props.center.lon, props.center.lat])
        .addTo(map)
      centerMarker.on('dragstart', () => node.classList.add('is-dragging'))
      centerMarker.on('dragend', () => {
        node.classList.remove('is-dragging')
        if (!props.interactiveMarkers) return
        const p = centerMarker!.getLngLat()
        emit('pick', { lat: p.lat, lon: p.wrap().lng })
      })
    }
    centerMarker
      .setDraggable(props.interactiveMarkers)
      .setLngLat([props.center.lon, props.center.lat])
  } else {
    centerMarker?.remove()
    centerMarker = null
  }
  if (props.radiusKm > 0)
    map.fitBounds(coordinateBounds(radiusRing(props.center, props.radiusKm), props.center.lon), {
      padding: { left: 48, right: 76, top: 76, bottom: 48 },
      duration: reduced.value ? 0 : 360,
    })
  else if (props.fitPoints && props.points.length)
    map.fitBounds(coordinateBounds([...props.points, props.center], props.center.lon), {
      padding: 64,
      maxZoom: 14,
      duration: reduced.value ? 0 : 360,
    })
  else
    map.easeTo({
      center: [props.center.lon, props.center.lat],
      zoom: props.zoom,
      duration: reduced.value ? 0 : 360,
    })
  drawConnection()
  scheduleMarkers()
}
function pickOnMap(event: MapMouseEvent) {
  if (props.picking) emit('pick', { lat: event.lngLat.lat, lon: event.lngLat.wrap().lng })
}
function chooseVisibleCenter() {
  if (fallback.value) {
    const p = fallbackRef.value?.visibleCenter()
    if (p) emit('pick', p)
  } else if (map) {
    const p = map.getCenter()
    emit('pick', { lat: p.lat, lon: p.wrap().lng })
  }
}
function zoomBy(amount: number) {
  if (fallback.value) fallbackRef.value?.zoomBy(amount)
  else map?.zoomTo((map.getZoom() || 0) + amount, { duration: reduced.value ? 0 : 360 })
}
function fullscreenChange() {
  isFullscreen.value = document.fullscreenElement === shell.value
}
async function fullscreen() {
  closeOptions()
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await shell.value?.requestFullscreen()
  } catch {
    emit('error', 'No se pudo ampliar el mapa. Puedes seguir usándolo aquí.')
  }
}
watch(() => props.points, drawPoints)
watch(() => props.selectedId, scheduleMarkers)
watch(
  () => props.interactiveMarkers,
  () => {
    const active = document.activeElement
    const restoreFocus =
      (active instanceof HTMLElement &&
        shell.value?.contains(active) &&
        active.closest(
          '.cultural-map__pin, .cultural-map__fallback-origin, .cultural-map__origin',
        )) ||
      [...markers.values()].some((entry) => entry.button.contains(active)) ||
      centerMarker?.getElement().contains(active) ||
      groupPanel.value?.contains(active)
    pendingFocus = false
    group.value = []
    markers.forEach((entry) => entry.marker.remove())
    markers.clear()
    centerMarker?.remove()
    centerMarker = null
    scheduleMarkers()
    updateCenter()
    if (restoreFocus)
      void nextTick(() =>
        shell.value?.querySelector<HTMLElement>('.cultural-map__controls button')?.focus(),
      )
  },
)
watch(() => [props.center, props.radiusKm, props.showOrigin], updateCenter, { deep: true })
watch(
  () => props.picking,
  (value) => {
    centerMarker?.setDraggable(props.interactiveMarkers)
    if (map) map.getCanvas().style.cursor = value ? 'crosshair' : ''
  },
)
watch(theme, () => {
  if (map?.getLayer('event-connection'))
    map.setPaintProperty('event-connection', 'line-color', css('--accent-ink'))
  if (map?.getLayer('map-background'))
    map.setPaintProperty(
      'map-background',
      'background-color',
      theme.value === 'dark' ? css('--light-text') : css('--canvas'),
    )
})
onMounted(() => {
  fullscreenSupported.value = Boolean(document.fullscreenEnabled && shell.value?.requestFullscreen)
  document.addEventListener('fullscreenchange', fullscreenChange)
  media = matchMedia('(prefers-reduced-motion: reduce)')
  motionChange()
  media.addEventListener('change', motionChange)
  window.addEventListener('radar-accessibility-change', motionChange)
  void initializeMap()
})
async function retryMap() {
  fallback.value = false
  ready.value = false
  tilesFailed.value = false
  observer?.disconnect()
  await nextTick()
  void initializeMap()
}
async function initializeMap() {
  const attempt = ++initializationAttempt
  pointsReady = false
  initializationTimer = setTimeout(() => {
    if (alive && !pointsReady && attempt === initializationAttempt)
      useFallback('El mapa avanzado no respondió. Puedes continuar con el mapa 2D.')
  }, 10000)
  try {
    const [mapLibrary, workerModule] = await Promise.all([
      import('maplibre-gl'),
      import('maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'),
    ])
    lib = mapLibrary
    if (!alive || attempt !== initializationAttempt || fallback.value) return
    lib.setWorkerUrl(workerModule.default)
    map = new lib.Map({
      container: element.value!,
      center: props.center ? [props.center.lon, props.center.lat] : [0, 22],
      zoom: props.center ? props.zoom : 1.6,
      attributionControl: false,
      cooperativeGestures: true,
      style: {
        version: 8,
        sources: {
          osm: {
            type: 'raster',
            tiles: [
              import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
            ],
            tileSize: 256,
            maxzoom: 19,
            attribution:
              '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
          },
        },
        layers: [
          {
            id: 'map-background',
            type: 'background',
            paint: {
              'background-color': theme.value === 'dark' ? css('--light-text') : css('--canvas'),
            },
          },
          {
            id: 'map-streets',
            type: 'raster',
            source: 'osm',
            paint: { 'raster-saturation': -0.8 },
          },
        ],
      },
    })
    map.addControl(new lib.AttributionControl({ compact: false }), 'bottom-right')
    map.on('style.load', () => {
      if (fallback.value) return
      ready.value = true
      drawPoints()
      updateCenter()
    })
    map.on('click', pickOnMap)
    map.on('move', scheduleMarkers)
    map.on('moveend', scheduleMarkers)
    map.on('sourcedata', (event) => {
      if (event.sourceId === 'event-points') scheduleMarkers()
    })
    map.on('webglcontextlost', () =>
      useFallback('Se perdió la aceleración gráfica. El mapa 2D sigue disponible.'),
    )
    map.on('error', (event) => {
      if (/worker|webgl|context|csp/i.test(event.error?.message || ''))
        useFallback('No se pudo iniciar el mapa avanzado. El mapa 2D sigue disponible.')
      else tilesFailed.value = true
    })
    observer = new ResizeObserver(() => {
      map?.resize()
      if (props.fitPoints || (props.center && props.radiusKm)) updateCenter()
      scheduleMarkers()
    })
    observer.observe(element.value!)
  } catch {
    useFallback('No se pudo iniciar el mapa avanzado. Puedes continuar con el mapa 2D.')
  }
}
onUnmounted(() => {
  alive = false
  initializationAttempt++
  clearTimeout(initializationTimer)
  cancelAnimationFrame(renderFrame)
  document.removeEventListener('fullscreenchange', fullscreenChange)
  observer?.disconnect()
  media?.removeEventListener('change', motionChange)
  window.removeEventListener('radar-accessibility-change', motionChange)
  markers.forEach((entry) => entry.marker.remove())
  centerMarker?.remove()
  map?.remove()
})
</script>
<template>
  <div
    ref="shell"
    class="cultural-map"
    :class="{
      'cultural-map--dark': theme === 'dark',
      'cultural-map--busy': busy,
      'cultural-map--picking': picking,
    }"
    :data-ready="ready"
    :data-reduced="reduced"
    :data-renderer="fallback ? '2d' : 'webgl'"
  >
    <div
      v-show="!fallback"
      ref="element"
      class="cultural-map__canvas"
      role="region"
      :aria-label="t(label)"
    />
    <MapFallback
      v-if="fallback"
      ref="fallbackRef"
      :points="points"
      :center="center"
      :radius-km="radiusKm"
      :zoom="zoom"
      :fit-points="fitPoints"
      :show-origin="showOrigin"
      :connect-origin="connectOrigin"
      :picking="picking"
      :busy="busy"
      :selected-id="selectedId"
      :interactive-markers="interactiveMarkers"
      @pick="emit('pick', $event)"
      @select="emit('select', $event)"
      @group="showGroup"
    />
    <MapRadius v-else :ring="ringScreen" :origin="originScreen" :busy="busy" />
    <details ref="options" class="cultural-map__options" @keydown.esc.stop.prevent="closeOptions">
      <summary>{{ t('Opciones del mapa') }}</summary>
      <div class="cultural-map__options-panel">
        <p>{{ t(fallback ? 'Modo compatible (2D)' : 'Modo avanzado') }}</p>
        <button type="button" @click="changeRenderer">
          {{ t(fallback ? 'Volver al mapa avanzado' : 'Usar mapa compatible (2D)') }}
        </button>
        <button v-if="fullscreenSupported" type="button" @click="fullscreen">
          {{ t(isFullscreen ? 'Salir de pantalla completa' : 'Mapa en pantalla completa') }}
        </button>
        <fieldset>
          <legend>{{ t('Mover el mapa sin arrastrar') }}</legend>
          <div class="cultural-map__pan">
            <button type="button" :aria-label="t('Mover al oeste')" @click="pan(-150, 0)">←</button
            ><button type="button" :aria-label="t('Mover al norte')" @click="pan(0, -150)">↑</button
            ><button type="button" :aria-label="t('Mover al sur')" @click="pan(0, 150)">↓</button
            ><button type="button" :aria-label="t('Mover al este')" @click="pan(150, 0)">→</button>
          </div>
        </fieldset>
        <p>{{ t('Usa Ctrl y la rueda o los botones + y − para ampliar.') }}</p>
      </div>
    </details>
    <span v-if="center && radiusKm" class="cultural-map__radius-label"
      >{{ t('Radio') }}: {{ radiusKm }} km</span
    >
    <div class="cultural-map__controls" :aria-label="t('Controles del mapa')">
      <button type="button" :aria-label="t('Acercar mapa')" @click="zoomBy(1)">+</button
      ><button type="button" :aria-label="t('Alejar mapa')" @click="zoomBy(-1)">−</button>
    </div>
    <div v-if="picking && (ready || fallback)" class="cultural-map__choose">
      <span>{{ t('Coloca el punto con un clic o usa el centro visible.') }}</span
      ><button type="button" @click="chooseVisibleCenter">
        {{ t('Buscar en el centro visible') }}
      </button>
    </div>
    <span v-if="fallback" class="visually-hidden" role="status">{{ t(fallbackReason) }}</span>
    <p v-else-if="tilesFailed" class="cultural-map__notice" role="status">
      {{ t('Algunas teselas no cargaron. Los puntos y la lista siguen disponibles.') }}
    </p>
    <div
      v-if="group.length"
      ref="groupPanel"
      class="cultural-map__group"
      role="dialog"
      :aria-label="t('Eventos de esta zona')"
      @keydown.esc.stop.prevent="closeGroup"
    >
      <button type="button" :aria-label="t('Cerrar grupo de eventos')" @click="closeGroup">
        {{ t('Cerrar') }} ×
      </button>
      <p>{{ group.length }} {{ t('eventos de esta zona') }}</p>
      <ul>
        <li v-for="point in group" :key="point.id">
          <button type="button" @click="selectGroup(point.id)">{{ point.label }} ↗</button>
        </li>
      </ul>
    </div>
    <span v-if="busy" class="visually-hidden" role="status">{{
      t('Buscando eventos alrededor del punto')
    }}</span>
  </div>
</template>
<style src="../styles/map.css"></style>
