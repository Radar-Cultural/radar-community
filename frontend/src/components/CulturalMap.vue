<script setup lang="ts">
// Vue adaptation of mapcn's theme/viewport/marker patterns. Original mapcn:
// Copyright (c) 2025 Anmoldeep Singh, MIT. https://github.com/AnmolSaini16/mapcn
// This implementation uses native MapLibre; it contains no React components.
import { onMounted, onUnmounted, ref, watch } from 'vue'
import type { Map as LibreMap, Marker, MapMouseEvent } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useTheme } from '../composables/useTheme'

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
  },
)
const emit = defineEmits<{
  select: [id: string]
  pick: [point: MapCenter]
  error: [message: string]
}>()
const { theme } = useTheme()
const element = ref<HTMLElement | null>(null)
const shell = ref<HTMLElement | null>(null)
const ready = ref(false)
const fullscreenSupported = ref(false)
const isFullscreen = ref(false)
const failed = ref(false)
const tilesFailed = ref(false)
const reduced = ref(false)
let lib: typeof import('maplibre-gl') | null = null
let map: LibreMap | null = null
let centerMarker: Marker | null = null
let markers: Marker[] = []
let observer: ResizeObserver | null = null
let media: MediaQueryList | null = null
let alive = true
let firstPaint = true

function css(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}
function motionChange() {
  reduced.value = Boolean(media?.matches)
  if (reduced.value) map?.stop()
}
function drawPoints() {
  if (!map || !lib) return
  markers.forEach((marker) => marker.remove())
  markers = []
  props.points.forEach((point, index) => {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'cultural-map__pin'
    button.setAttribute('aria-label', `${point.demo ? 'DEMO · ' : ''}${point.label}`)
    button.setAttribute('aria-pressed', String(point.id === props.selectedId))
    button.style.setProperty('--pin-animation', index < 8 ? 'map-pin-pop' : 'none')
    button.style.setProperty('--pin-delay', `${Math.min(index, 7) * 40}ms`)
    const shape = document.createElement('span')
    shape.className = 'cultural-map__pin-shape'
    const glyph = document.createElement('span')
    glyph.textContent = point.demo ? 'D' : '•'
    shape.append(glyph)
    shape.setAttribute('aria-hidden', 'true')
    button.append(shape)
    button.addEventListener('click', (event) => {
      event.stopPropagation()
      emit('select', point.id)
    })
    markers.push(
      new lib!.Marker({ element: button, anchor: 'bottom' })
        .setLngLat([point.lon, point.lat])
        .addTo(map!),
    )
  })
  if (firstPaint && props.fitPoints && props.points.length) {
    const bounds = new lib.LngLatBounds()
    props.points.forEach((point) => bounds.extend([point.lon, point.lat]))
    map.fitBounds(bounds, {
      padding: { left: 45, right: 100, top: 80, bottom: 45 },
      maxZoom: 12,
      duration: 0,
    })
    firstPaint = false
  }
}
function drawConnection() {
  if (!map || !ready.value) return
  const target = props.points[0]
  if (map.getLayer('event-connection')) map.removeLayer('event-connection')
  if (map.getSource('event-connection')) map.removeSource('event-connection')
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
          [target.lon, target.lat],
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
  if (!map || !lib) return
  if (!props.center) {
    centerMarker?.remove()
    centerMarker = null
    if (!props.fitPoints)
      map.easeTo({ center: [0, 22], zoom: 1.6, duration: reduced.value ? 0 : 720 })
    return
  }
  if (!props.showOrigin) {
    centerMarker?.remove()
    centerMarker = null
    map.easeTo({
      center: [props.center.lon, props.center.lat],
      zoom: props.zoom,
      duration: reduced.value ? 0 : 720,
    })
    return
  }
  if (!centerMarker) {
    const node = document.createElement('div')
    node.className = 'cultural-map__origin'
    const pulse = document.createElement('span')
    pulse.className = 'cultural-map__pulse'
    const dot = document.createElement('span')
    dot.className = 'cultural-map__origin-dot'
    node.append(pulse, dot)
    node.setAttribute('aria-label', 'Punto elegido para la búsqueda')
    centerMarker = new lib.Marker({ element: node, draggable: props.picking })
      .setLngLat([props.center.lon, props.center.lat])
      .addTo(map)
    centerMarker.on('dragstart', () => node.classList.add('is-dragging'))
    centerMarker.on('dragend', () => {
      node.classList.remove('is-dragging')
      const point = centerMarker!.getLngLat()
      emit('pick', { lat: point.lat, lon: point.lng })
    })
  }
  centerMarker.setDraggable(props.picking).setLngLat([props.center.lon, props.center.lat])
  if (props.fitPoints && props.points.length) {
    const bounds = new lib.LngLatBounds(
      [props.center.lon, props.center.lat],
      [props.center.lon, props.center.lat],
    )
    props.points.forEach((point) => bounds.extend([point.lon, point.lat]))
    map.fitBounds(bounds, {
      padding: { left: 45, right: 100, top: 80, bottom: 45 },
      maxZoom: 14,
      duration: reduced.value ? 0 : 720,
    })
  } else
    map.easeTo({
      center: [props.center.lon, props.center.lat],
      zoom: props.zoom,
      duration: reduced.value ? 0 : 720,
    })
  drawConnection()
}
function pickOnMap(event: MapMouseEvent) {
  if (props.picking) emit('pick', { lat: event.lngLat.lat, lon: event.lngLat.lng })
}
function chooseVisibleCenter() {
  if (!map) return
  const point = map.getCenter()
  emit('pick', { lat: point.lat, lon: point.lng })
}
function zoomBy(amount: number) {
  map?.zoomTo((map?.getZoom() ?? 0) + amount, { duration: reduced.value ? 0 : 360 })
}
function fullscreenChange() {
  isFullscreen.value = document.fullscreenElement === shell.value
}
async function fullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await shell.value?.requestFullscreen()
  } catch {
    emit('error', 'No se pudo ampliar el mapa. Puedes seguir usándolo aquí.')
  }
}
watch(() => props.points, drawPoints)
watch(
  () => props.selectedId,
  () =>
    markers.forEach((marker, index) =>
      marker
        .getElement()
        .setAttribute('aria-pressed', String(props.points[index]?.id === props.selectedId)),
    ),
)
watch(() => props.center, updateCenter, { deep: true })
watch(() => props.showOrigin, updateCenter)
watch(
  () => props.picking,
  (value) => {
    centerMarker?.setDraggable(value)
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
onMounted(async () => {
  fullscreenSupported.value = Boolean(document.fullscreenEnabled && shell.value?.requestFullscreen)
  document.addEventListener('fullscreenchange', fullscreenChange)
  media = matchMedia('(prefers-reduced-motion: reduce)')
  motionChange()
  media.addEventListener('change', motionChange)
  try {
    lib = await import('maplibre-gl')
    lib.setWorkerUrl(workerUrl)
    if (!alive || !element.value) return
    map = new lib.Map({
      container: element.value,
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
    map.on('load', () => {
      ready.value = true
      drawPoints()
      updateCenter()
    })
    map.on('click', pickOnMap)
    map.on('error', () => {
      tilesFailed.value = true
    })
    observer = new ResizeObserver(() => map?.resize())
    observer.observe(element.value)
  } catch {
    failed.value = true
    emit(
      'error',
      'El mapa no está disponible en este navegador. Puedes consultar los eventos en la lista.',
    )
  }
})
onUnmounted(() => {
  alive = false
  document.removeEventListener('fullscreenchange', fullscreenChange)
  observer?.disconnect()
  media?.removeEventListener('change', motionChange)
  markers.forEach((marker) => marker.remove())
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
  >
    <div ref="element" class="cultural-map__canvas" role="region" :aria-label="label" />
    <div v-if="!failed" class="cultural-map__controls" aria-label="Controles del mapa">
      <button type="button" aria-label="Acercar mapa" @click="zoomBy(1)">+</button>
      <button type="button" aria-label="Alejar mapa" @click="zoomBy(-1)">−</button>
      <button
        v-if="fullscreenSupported"
        type="button"
        :aria-label="isFullscreen ? 'Salir de pantalla completa' : 'Mapa en pantalla completa'"
        @click="fullscreen"
      >
        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5" />
        </svg>
      </button>
    </div>
    <div v-if="picking && ready" class="cultural-map__choose">
      <span>Coloca o arrastra el punto</span>
      <button type="button" @click="chooseVisibleCenter">Buscar en el centro visible</button>
    </div>
    <p v-if="failed" class="cultural-map__notice" role="status">
      El mapa no está disponible. La lista de eventos sigue accesible.
    </p>
    <p v-else-if="tilesFailed" class="cultural-map__notice" role="status">
      Algunas teselas no cargaron. Los puntos y la lista siguen disponibles.
    </p>
    <span v-if="busy" class="visually-hidden" role="status"
      >Buscando eventos alrededor del punto</span
    >
  </div>
</template>

<style src="../styles/map.css"></style>
