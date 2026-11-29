<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { formatEventDate } from '../api/formatDate'
import { listEvents, searchPlaces, type CulturalEvent, type CulturalPlace } from '../api/radar'
import { nearbyDiscovery, type DiscoveryEvent } from '../api/discovery'
import { setPageMeta } from '../api/pageMeta'
import CulturalMap, { type MapCenter, type MapPoint } from './CulturalMap.vue'
import RequestLoader from './RequestLoader.vue'

const selected = ref<DiscoveryEvent | null>(null)
const dialog = ref<HTMLDialogElement | null>(null)
const events = ref<DiscoveryEvent[]>([])
const places = ref<CulturalPlace[]>([])
const placeQuery = ref('')
const placeState = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
const state = ref<'loading' | 'ready' | 'error'>('loading')
const center = ref<MapCenter | null>(null)
const picking = ref(false)
const message = ref('')
const page = ref(1)
const pageSize = ref(36)
const requestedSize = ref(36)
const count = ref(0)
const hasNext = ref(false)
const radius = ref(50)
const days = ref(30)
const order = ref<'distance' | 'starts_at'>('starts_at')
const latitude = ref<string | number>('')
const longitude = ref<string | number>('')
const locationPending = ref(false)
let request: AbortController | null = null
let placeRequest: AbortController | null = null
let previousFocus: HTMLElement | null = null
let alive = true

function coordinates(event: CulturalEvent): MapCenter | null {
  const place = event.place
  if (!place || place.latitude === null || place.longitude === null) return null
  const lat = Number(place.latitude),
    lon = Number(place.longitude)
  return Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180
    ? { lat, lon }
    : null
}
const points = computed<MapPoint[]>(() =>
  events.value.flatMap((event) => {
    const point = coordinates(event)
    return point
      ? [{ id: event.id, ...point, label: event.title, demo: event.title.startsWith('DEMO') }]
      : []
  }),
)
const unmapped = computed(() => events.value.length - points.value.length)
async function showEvent(event: DiscoveryEvent) {
  previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
  selected.value = event
  await nextTick()
  dialog.value?.showModal()
}
function selectPin(id: string) {
  const event = events.value.find((item) => item.id === id)
  if (event) void showEvent(event)
}
function closeDialog() {
  dialog.value?.close()
}
function dialogClosed() {
  selected.value = null
  previousFocus?.focus()
}
async function loadEvents(nextPage = 1) {
  request?.abort()
  const current = new AbortController()
  request = current
  state.value = 'loading'
  try {
    const now = Date.now()
    const from = new Date(now).toISOString()
    const to = new Date(now + days.value * 86400000).toISOString()
    const data = center.value
      ? await nearbyDiscovery(
          {
            ...center.value,
            radius_km: radius.value,
            from,
            to,
            proximity_order: order.value,
            page: nextPage,
            page_size: pageSize.value,
          },
          current.signal,
        )
      : await listEvents(
          {
            not_finished_at: from,
            to,
            status: 'EventScheduled',
            page_size: pageSize.value,
            page: nextPage,
            ordering: 'starts_at',
          },
          current.signal,
        )
    if (current.signal.aborted) return
    events.value = data.results
    count.value = data.count
    hasNext.value = Boolean(data.next)
    page.value = nextPage
    state.value = 'ready'
  } catch {
    if (!current.signal.aborted) state.value = 'error'
  }
}
function applyPageSize() {
  const value = Number(requestedSize.value)
  if (!Number.isInteger(value) || value < 1 || value > 100) {
    message.value = 'Elige entre 1 y 100 eventos por página del mapa.'
    return
  }
  pageSize.value = value
  void loadEvents(1)
}
function choosePoint(point: MapCenter) {
  center.value = point
  latitude.value = point.lat.toFixed(5)
  longitude.value = point.lon.toFixed(5)
  message.value = 'Punto actualizado. La distancia es en línea recta, no una ruta por calles.'
  void loadEvents(1)
}
function chooseCoordinates() {
  const lat = Number(latitude.value),
    lon = Number(longitude.value)
  if (
    !String(latitude.value).trim() ||
    !String(longitude.value).trim() ||
    !Number.isFinite(lat) ||
    !Number.isFinite(lon) ||
    Math.abs(lat) > 90 ||
    Math.abs(lon) > 180
  ) {
    message.value = 'Introduce una latitud entre −90 y 90 y una longitud entre −180 y 180.'
    return
  }
  picking.value = true
  choosePoint({ lat, lon })
}
function useLocation() {
  if (!navigator.geolocation) {
    message.value =
      'Este navegador no ofrece ubicación. Puedes elegir un punto o buscar un recinto.'
    return
  }
  locationPending.value = true
  message.value = 'Solicitando tu ubicación…'
  navigator.geolocation.getCurrentPosition(
    (position) => {
      if (!alive) return
      locationPending.value = false
      picking.value = false
      choosePoint({ lat: position.coords.latitude, lon: position.coords.longitude })
    },
    () => {
      if (!alive) return
      locationPending.value = false
      message.value = 'No pudimos acceder a tu ubicación. Puedes colocar un punto sin compartirla.'
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 },
  )
}
async function findPlace() {
  placeRequest?.abort()
  const current = new AbortController()
  placeRequest = current
  if (!placeQuery.value.trim()) {
    places.value = []
    placeState.value = 'idle'
    return
  }
  placeState.value = 'loading'
  try {
    const data = await searchPlaces(placeQuery.value.trim(), current.signal)
    if (current.signal.aborted) return
    places.value = data.results.filter(
      (place) => place.latitude !== null && place.longitude !== null,
    )
    placeState.value = 'ready'
  } catch {
    if (!current.signal.aborted) placeState.value = 'error'
  }
}
function choosePlace(place: CulturalPlace) {
  if (place.latitude === null || place.longitude === null) return
  places.value = []
  placeQuery.value = place.name
  picking.value = false
  choosePoint({ lat: Number(place.latitude), lon: Number(place.longitude) })
}
function showWorld() {
  center.value = null
  picking.value = false
  message.value = ''
  void loadEvents(1)
}
watch([radius, days, order], () => void loadEvents(1))
onMounted(() => {
  setPageMeta(
    'Mapa cultural',
    'Explora eventos culturales publicados en el mapa o encuentra los más cercanos a ti.',
  )
  const params = new URLSearchParams(location.search)
  const lat = Number(params.get('lat')),
    lon = Number(params.get('lon'))
  if (
    params.has('lat') &&
    params.has('lon') &&
    Number.isFinite(lat) &&
    Number.isFinite(lon) &&
    Math.abs(lat) <= 90 &&
    Math.abs(lon) <= 180
  )
    center.value = { lat, lon }
  void loadEvents()
})
onUnmounted(() => {
  alive = false
  request?.abort()
  placeRequest?.abort()
})
</script>

<template>
  <section class="explore-map" aria-labelledby="map-title">
    <header class="page-width explore-map__heading">
      <div>
        <p class="flow-kicker">La cultura en el mundo</p>
        <h1 id="map-title">Un punto de partida<br /><span>muchos encuentros</span></h1>
      </div>
      <p>
        Explora el catálogo por lugar y fecha. Tu ubicación sólo se solicita al pulsar el botón y no
        se asocia con tu cuenta.
      </p>
    </header>
    <div class="page-width">
      <div class="explore-map__toolbar">
        <div class="explore-map__actions">
          <button type="button" :disabled="locationPending" @click="useLocation">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <circle cx="12" cy="12" r="6" />
              <path d="M12 2v4m0 12v4M2 12h4m12 0h4" /></svg
            >{{ locationPending ? 'Localizando…' : 'Usar mi ubicación' }}
          </button>
          <button type="button" :aria-pressed="picking" @click="picking = !picking">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M12 21S5 14 5 9a7 7 0 0 1 14 0c0 5-7 12-7 12Z" />
              <circle cx="12" cy="9" r="2" /></svg
            >Colocar un punto
          </button>
          <button v-if="center" type="button" @click="showWorld">Ver el mundo</button>
        </div>
        <form class="explore-map__search" role="search" @submit.prevent="findPlace">
          <label class="visually-hidden" for="map-place">Ciudad o recinto del catálogo</label
          ><input
            id="map-place"
            v-model="placeQuery"
            type="search"
            maxlength="120"
            placeholder="Ciudad o recinto del catálogo"
          /><button type="submit" :disabled="placeState === 'loading'">Buscar</button>
        </form>
      </div>
      <div v-if="placeState !== 'idle'" class="explore-map__places">
        <p v-if="placeState === 'loading'" role="status">Buscando lugares…</p>
        <p v-else-if="placeState === 'error'" role="alert">
          No pudimos buscar lugares. Vuelve a intentarlo.
        </p>
        <ul v-else-if="places.length">
          <li v-for="place in places" :key="place.id">
            <button type="button" @click="choosePlace(place)">
              {{ place.name }} <small>{{ place.locality }}, {{ place.country_code }}</small>
            </button>
          </li>
        </ul>
        <p v-else>No hay recintos con coordenadas para esta búsqueda.</p>
      </div>
      <div class="explore-map__filters">
        <form @submit.prevent="applyPageSize">
          <label for="map-page-size">Eventos por página del mapa (1–100)</label>
          <input
            id="map-page-size"
            v-model.number="requestedSize"
            type="number"
            min="1"
            max="100"
            step="1"
            required
            style="width: 6rem"
          />
          <button type="submit">Aplicar cantidad</button>
        </form>
        <label
          >Próximas fechas<select v-model.number="days">
            <option :value="7">7 días</option>
            <option :value="30">30 días</option>
            <option :value="90">90 días</option>
          </select></label
        >
        <label
          >Distancia máxima<select v-model.number="radius" :disabled="!center">
            <option v-for="value in [10, 25, 50, 100, 500]" :key="value" :value="value">
              {{ value }} km
            </option>
          </select></label
        >
        <label
          >Ordenar por<select v-model="order" :disabled="!center">
            <option value="starts_at">Fecha más próxima</option>
            <option value="distance">Menor distancia</option>
          </select></label
        >
        <details class="explore-map__coordinates">
          <summary>Usar coordenadas</summary>
          <form @submit.prevent="chooseCoordinates">
            <label
              >Latitud<input
                v-model="latitude"
                type="number"
                min="-90"
                max="90"
                step="any"
                required /></label
            ><label
              >Longitud<input
                v-model="longitude"
                type="number"
                min="-180"
                max="180"
                step="any"
                required /></label
            ><button type="submit">Buscar alrededor</button>
          </form>
        </details>
      </div>
      <p v-if="message" class="explore-map__message" role="status">{{ message }}</p>
      <div class="explore-map__layout">
        <div class="explore-map__surface">
          <CulturalMap
            :points="points"
            :center="center"
            :radius-km="radius"
            :fit-points="!center"
            :picking="picking"
            :busy="state === 'loading' && !!center"
            :selected-id="selected?.id"
            @pick="choosePoint"
            @select="selectPin"
            @error="message = $event"
          />
        </div>
        <section
          class="explore-map__results"
          aria-labelledby="map-results-title"
          :aria-busy="state === 'loading'"
        >
          <div class="explore-map__result-head">
            <p class="flow-kicker">{{ center ? 'Alrededor de tu punto' : 'Sin límite de país' }}</p>
            <h2 id="map-results-title">{{ center ? 'Cerca de aquí' : 'Por descubrir' }}</h2>
            <p v-if="state === 'ready'">
              {{ count }} {{ count === 1 ? 'evento' : 'eventos' }} · Página {{ page }} ·
              {{ events.length }} en esta página
            </p>
          </div>
          <RequestLoader v-if="state === 'loading'" text="Buscando eventos publicados" />
          <div v-else-if="state === 'error'" role="alert">
            <p>No pudimos cargar los eventos.</p>
            <button type="button" @click="loadEvents(page)">Reintentar</button>
          </div>
          <p v-else-if="!events.length" class="explore-map__empty">
            No hay eventos en este rango. Prueba otras fechas, amplía la distancia o explora el
            mundo.
          </p>
          <ol v-else>
            <li v-for="event in events" :key="event.id">
              <button type="button" @click="showEvent(event)">
                <span class="explore-map__date">{{
                  formatEventDate(event.starts_at, event.time_zone, 'long')
                }}</span
                ><strong>{{ event.title }}</strong
                ><span>{{ event.place?.name || 'En línea' }}</span
                ><small v-if="event.distance_km !== undefined"
                  >{{ event.distance_km.toLocaleString('es-MX', { maximumFractionDigits: 1 }) }} km
                  en línea recta</small
                ><span class="explore-map__result-arrow" aria-hidden="true">↗</span>
              </button>
            </li>
          </ol>
          <p v-if="state === 'ready' && unmapped" class="explore-map__footnote">
            {{ unmapped }} {{ unmapped === 1 ? 'evento sin punto' : 'eventos sin punto' }} en esta
            página: en línea o sin coordenadas publicadas. Puedes abrirlos desde la lista.
          </p>
          <nav
            v-if="state === 'ready' && (page > 1 || hasNext)"
            class="explore-map__pages"
            aria-label="Páginas de eventos"
          >
            <button type="button" :disabled="page === 1" @click="loadEvents(page - 1)">
              <span>Anterior</span>
            </button>
            <button type="button" :disabled="!hasNext" @click="loadEvents(page + 1)">
              Siguiente
            </button>
          </nav>
        </section>
      </div>
      <p class="explore-map__privacy">
        Los puntos y grupos sólo incluyen los eventos de esta página de resultados. Las distancias
        son aproximadas y no calculan trayectos. <a href="/agenda/">Explorar en la agenda</a>
      </p>
    </div>
    <dialog
      v-if="selected"
      ref="dialog"
      class="event-peek"
      aria-labelledby="peek-title"
      @close="dialogClosed"
    >
      <button
        class="event-peek__close"
        type="button"
        aria-label="Cerrar detalles"
        @click="closeDialog"
      >
        ×
      </button>
      <p class="flow-kicker">{{ selected.categories[0]?.name || 'Evento cultural' }}</p>
      <h2 id="peek-title">{{ selected.title }}</h2>
      <p>{{ selected.summary }}</p>
      <dl>
        <div>
          <dt>Cuándo</dt>
          <dd>{{ formatEventDate(selected.starts_at, selected.time_zone, 'full') }}</dd>
        </div>
        <div>
          <dt>Dónde</dt>
          <dd>
            {{
              selected.place
                ? [selected.place.name, selected.place.locality, selected.place.country_code]
                    .filter(Boolean)
                    .join(', ')
                : 'En línea'
            }}
          </dd>
        </div>
        <div v-if="selected.distance_km !== undefined">
          <dt>Distancia aproximada</dt>
          <dd>{{ selected.distance_km }} km en línea recta</dd>
        </div>
      </dl>
      <a class="flow-button" :href="`/eventos/${encodeURIComponent(selected.slug)}/`"
        >Ver evento completo <span aria-hidden="true">↗</span></a
      >
    </dialog>
  </section>
</template>

<style src="../styles/map-page.css"></style>
