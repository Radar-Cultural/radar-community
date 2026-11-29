<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import {
  listCategories,
  listEvents,
  searchPlaces,
  type CulturalCategory,
  type CulturalPlace,
  type EventQuery,
} from '../api/radar'
import { discoverEvents, nearbyDiscovery, type DiscoveryEvent } from '../api/discovery'
import { setPageMeta } from '../api/pageMeta'
import EventTile from './EventTile.vue'
import RequestLoader from './RequestLoader.vue'

const events = ref<DiscoveryEvent[]>([])
const categories = ref<CulturalCategory[]>([])
const places = ref<CulturalPlace[]>([])
const state = ref<'loading' | 'ready' | 'error'>('loading')
const loadingMore = ref(false)
const catalogError = ref(false)
const placeState = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
const order = ref<'discover' | 'date' | 'distance'>('discover')
const discoveryChoice = ref<'auto' | 'random'>('auto')
const feedMode = ref<'random' | 'personalized' | 'proximity' | 'date'>('random')
const filters = reactive({ q: '', category: '', attendance_mode: '', days: 30, radius: 50 })
const applied = ref({ ...filters })
const placeQuery = ref('')
const selectedPlace = ref<CulturalPlace | null>(null)
const center = ref<{ lat: number; lon: number } | null>(null)
const locationMessage = ref('')
const locating = ref(false)
const filtersOpen = ref(window.innerWidth > 650)
const compactFilters = window.matchMedia('(max-width: 650px)')
function onFilterLayout(event: MediaQueryListEvent) {
  filtersOpen.value = !event.matches
}
const total = ref(0)
const page = ref(1)
const nextCursor = ref<string | null>(null)
const hasMore = ref(false)
let request: AbortController | undefined
let placeRequest: AbortController | undefined
const catalogRequest = new AbortController()
const feedLabel = computed(
  () =>
    ({
      random: 'Una mezcla para descubrir',
      personalized: 'Elegidos según tus gustos',
      proximity: 'Alrededor del punto elegido',
      date: 'Lo que viene primero',
    })[feedMode.value],
)

async function loadCatalog() {
  catalogError.value = false
  try {
    const collected: CulturalCategory[] = []
    for (let index = 1; index <= 20; index++) {
      const result = await listCategories(index, catalogRequest.signal)
      collected.push(...result.results)
      if (!result.next) break
    }
    categories.value = collected
  } catch {
    if (!catalogRequest.signal.aborted) catalogError.value = true
  }
}

async function load(more = false) {
  request?.abort()
  const current = new AbortController()
  request = current
  if (more) loadingMore.value = true
  else state.value = 'loading'
  try {
    const now = new Date()
    const until = new Date(now)
    until.setDate(until.getDate() + applied.value.days)
    const common: EventQuery = {
      q: applied.value.q.trim(),
      category: applied.value.category || undefined,
      attendance_mode: (applied.value.attendance_mode ||
        undefined) as EventQuery['attendance_mode'],
      not_finished_at: now.toISOString(),
      to: until.toISOString(),
      status: 'EventScheduled',
      page_size: 12,
      place: selectedPlace.value?.id,
    }
    const nextPage = more ? page.value + 1 : 1
    let results: DiscoveryEvent[]
    let count: number
    let next: string | null
    let mode: typeof feedMode.value
    if (center.value) {
      const data = await nearbyDiscovery(
        {
          lat: center.value.lat,
          lon: center.value.lon,
          radius_km: applied.value.radius,
          from: now.toISOString(),
          to: until.toISOString(),
          q: common.q,
          category: common.category,
          attendance_mode: common.attendance_mode,
          proximity_order: order.value === 'distance' ? 'distance' : 'starts_at',
          page: nextPage,
        },
        current.signal,
      )
      results = data.results
      count = data.count
      next = data.next
      mode = 'proximity'
    } else if (order.value === 'discover') {
      const data = await discoverEvents(
        common,
        more ? nextCursor.value : null,
        current.signal,
        discoveryChoice.value,
      )
      results = data.results
      count = data.count
      next = data.next
      mode = data.mode
    } else {
      const data = await listEvents(
        { ...common, ordering: 'starts_at', page: nextPage },
        current.signal,
      )
      results = data.results
      count = data.count
      next = data.next
      mode = 'date'
    }
    if (current.signal.aborted) return
    events.value = more ? [...events.value, ...results] : results
    total.value = count
    hasMore.value = Boolean(next)
    feedMode.value = mode
    nextCursor.value = next
      ? new URL(next, window.location.origin).searchParams.get('cursor')
      : null
    page.value = nextPage
    state.value = 'ready'
  } catch (cause) {
    if (!current.signal.aborted) {
      state.value = 'error'
      locationMessage.value =
        cause instanceof Error ? cause.message : 'No pudimos consultar los eventos.'
    }
  } finally {
    if (!current.signal.aborted) loadingMore.value = false
  }
}
function apply() {
  applied.value = { ...filters }
  nextCursor.value = null
  void load()
}
function chooseOrder(value: 'discover' | 'date' | 'distance') {
  order.value = value
  if (value === 'discover') center.value = null
  apply()
}
function chooseDiscovery(mode: 'auto' | 'random') {
  discoveryChoice.value = mode
  chooseOrder('discover')
}
async function findPlace() {
  placeRequest?.abort()
  if (!placeQuery.value.trim()) {
    places.value = []
    placeState.value = 'idle'
    return
  }
  const current = new AbortController()
  placeRequest = current
  placeState.value = 'loading'
  try {
    const data = await searchPlaces(placeQuery.value.trim(), current.signal)
    if (!current.signal.aborted) {
      places.value = data.results
      placeState.value = 'ready'
    }
  } catch {
    if (!current.signal.aborted) placeState.value = 'error'
  }
}
function choosePlace(place: CulturalPlace) {
  selectedPlace.value = place
  placeQuery.value = place.name
  places.value = []
  center.value = null
  if (order.value === 'distance') order.value = 'date'
  locationMessage.value = `Eventos en ${place.name}`
  apply()
}
function clearLocation() {
  center.value = null
  selectedPlace.value = null
  placeQuery.value = ''
  places.value = []
  locationMessage.value = ''
  if (order.value === 'distance') order.value = 'discover'
  apply()
}
function useLocation() {
  if (!navigator.geolocation) {
    locationMessage.value = 'Tu navegador no ofrece ubicación. Puedes buscar un recinto.'
    return
  }
  locating.value = true
  locationMessage.value = 'Esperando tu permiso de ubicación…'
  navigator.geolocation.getCurrentPosition(
    (position) => {
      center.value = { lat: position.coords.latitude, lon: position.coords.longitude }
      selectedPlace.value = null
      placeQuery.value = ''
      order.value = 'distance'
      locating.value = false
      locationMessage.value =
        'Ubicación usada solo para esta consulta. Las distancias son en línea recta.'
      apply()
    },
    () => {
      locating.value = false
      locationMessage.value =
        'No pudimos obtener tu ubicación. Busca un recinto o explora por fecha.'
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 },
  )
}
function clearFilters() {
  Object.assign(filters, { q: '', category: '', attendance_mode: '', days: 30, radius: 50 })
  clearLocation()
}
onMounted(() => {
  compactFilters.addEventListener('change', onFilterLayout)
  setPageMeta(
    'Agenda cultural',
    'Encuentra eventos culturales por tus gustos, fecha o ubicación en Radar Cultural.',
  )
  void loadCatalog()
  apply()
})
onUnmounted(() => {
  compactFilters.removeEventListener('change', onFilterLayout)
  request?.abort()
  placeRequest?.abort()
  catalogRequest.abort()
})
</script>

<template>
  <section class="agenda page-width" aria-labelledby="agenda-title">
    <header class="agenda__intro">
      <div>
        <p class="agenda__kicker">Agenda cultural</p>
        <h1 id="agenda-title">Tu próximo<br /><span>encuentro cultural</span></h1>
      </div>
      <div class="agenda__intro-aside">
        <p>
          Hay muchas maneras de encontrar algo que te mueva. Explora, elige una fecha o descubre qué
          pasa cerca.
        </p>
        <a href="/mapa/">Explorar en el mapa <span aria-hidden="true">↗</span></a>
      </div>
      <span class="agenda__petal" aria-hidden="true"></span>
    </header>
    <div class="agenda__toolbar" role="group" aria-label="Orden de los eventos">
      <div class="agenda__orders">
        <button type="button" :aria-pressed="order === 'discover'" @click="chooseOrder('discover')">
          Descubrir
        </button>
        <button type="button" :aria-pressed="order === 'date'" @click="chooseOrder('date')">
          Por fecha
        </button>
        <button
          type="button"
          :aria-pressed="order === 'distance'"
          :disabled="!center"
          @click="chooseOrder('distance')"
        >
          Por distancia
        </button>
      </div>
      <a href="/cuenta/#gustos">Ajustar mis gustos ↗</a>
    </div>
    <div class="agenda__layout">
      <details
        class="agenda__sidebar"
        :open="filtersOpen"
        @toggle="filtersOpen = ($event.target as HTMLDetailsElement).open"
      >
        <summary>Filtros <span>Disciplina, fecha y distancia</span></summary>
        <form class="agenda__filters" @submit.prevent="apply">
          <div class="agenda__filter-head">
            <h2>Encuentra tu plan</h2>
            <button type="button" @click="clearFilters">Limpiar</button>
          </div>
          <label for="agenda-query"
            >Qué te interesa<input
              id="agenda-query"
              v-model="filters.q"
              type="search"
              maxlength="120"
              placeholder="Música, talleres, cine…"
          /></label>
          <label for="agenda-category"
            >Disciplina<select id="agenda-category" v-model="filters.category">
              <option value="">Todas</option>
              <option v-for="item in categories" :key="item.id" :value="item.slug">
                {{ item.name }}
              </option>
            </select></label
          >
          <p v-if="catalogError" class="agenda__note" role="alert">
            No se pudieron cargar las disciplinas.
            <button type="button" @click="loadCatalog">Reintentar</button>
          </p>
          <label for="agenda-mode"
            >Modalidad<select id="agenda-mode" v-model="filters.attendance_mode">
              <option value="">Todas</option>
              <option value="OfflineEventAttendanceMode">Presencial</option>
              <option value="OnlineEventAttendanceMode">En línea</option>
              <option value="MixedEventAttendanceMode">Híbrida</option>
            </select></label
          >
          <fieldset>
            <legend>Cuándo</legend>
            <label for="agenda-days"
              >Ventana de tiempo<select id="agenda-days" v-model.number="filters.days">
                <option :value="7">Próximos 7 días</option>
                <option :value="30">Próximos 30 días</option>
                <option :value="90">Próximos 90 días</option>
              </select></label
            >
          </fieldset>
          <fieldset>
            <legend>Qué tan cerca</legend>
            <label for="agenda-radius"
              >Radio de búsqueda<select
                id="agenda-radius"
                v-model.number="filters.radius"
                :disabled="!center"
              >
                <option :value="10">10 km</option>
                <option :value="25">25 km</option>
                <option :value="50">50 km</option>
                <option :value="100">100 km</option>
                <option :value="500">500 km</option>
              </select></label
            ><button
              class="agenda__location-button"
              type="button"
              :disabled="locating"
              @click="useLocation"
            >
              {{ locating ? 'Localizando…' : 'Usar mi ubicación' }}
              <span aria-hidden="true">⌖</span>
            </button>
          </fieldset>
          <button class="agenda__apply" type="submit">
            Aplicar filtros <span aria-hidden="true">↗</span>
          </button>
        </form>
        <form class="agenda__place-search" @submit.prevent="findPlace">
          <label for="agenda-place"
            >O busca un recinto o ciudad del catálogo<input
              id="agenda-place"
              v-model="placeQuery"
              type="search"
              maxlength="120"
              placeholder="Ciudad o recinto" /></label
          ><button type="submit" :disabled="placeState === 'loading'">Buscar lugar</button>
        </form>
        <p v-if="placeState === 'error'" class="agenda__note" role="alert">
          No pudimos buscar lugares. Inténtalo de nuevo.
        </p>
        <p v-if="placeState === 'ready' && !places.length && !selectedPlace" class="agenda__note">
          No encontramos lugares con ese nombre.
        </p>
        <ul v-if="places.length" class="agenda__places">
          <li v-for="place in places" :key="place.id">
            <button type="button" @click="choosePlace(place)">
              {{ place.name
              }}<small>{{ [place.locality, place.country_code].filter(Boolean).join(', ') }}</small>
            </button>
          </li>
        </ul>
        <button
          v-if="center || selectedPlace"
          class="agenda__clear-place"
          type="button"
          @click="clearLocation"
        >
          Quitar ubicación ×
        </button>
        <p class="agenda__note" role="status">{{ locationMessage }}</p>
      </details>
      <div class="agenda__results" :aria-busy="state === 'loading'">
        <div class="agenda__results-head">
          <div>
            <p class="agenda__kicker">{{ feedLabel }}</p>
            <h2>Encuentra lo que pasa</h2>
          </div>
          <span v-if="state === 'ready'" role="status"
            >{{ total }} {{ total === 1 ? 'evento' : 'eventos' }}</span
          >
        </div>
        <div
          v-if="order === 'discover' && !center"
          class="agenda__discovery-choice"
          role="group"
          aria-label="Tipo de descubrimiento"
        >
          <button
            type="button"
            :aria-pressed="discoveryChoice === 'auto'"
            @click="chooseDiscovery('auto')"
          >
            Selección automática
          </button>
          <button
            type="button"
            :aria-pressed="discoveryChoice === 'random'"
            @click="chooseDiscovery('random')"
          >
            Explorar al azar
          </button>
          <p v-if="discoveryChoice === 'random'">
            Este cambio es temporal y no modifica tus gustos guardados.
          </p>
        </div>
        <p class="agenda__explanation">
          {{
            feedMode === 'personalized'
              ? 'Tus gustos declarados guían esta selección, con espacio para descubrir algo diferente.'
              : feedMode === 'random'
                ? 'Una selección al azar, sin seguir tus clics. Con cuenta puedes guardar tus gustos.'
                : feedMode === 'proximity'
                  ? 'El radio y la fecha se filtran por separado. Puedes ordenar por distancia o por fecha.'
                  : 'Los eventos están ordenados por su próxima fecha.'
          }}
        </p>
        <div v-if="state === 'loading'" class="agenda__state">
          <RequestLoader text="Buscando encuentros culturales…" />
        </div>
        <div v-else-if="state === 'error'" class="agenda__state" role="alert">
          <h3>No pudimos consultar la agenda</h3>
          <p>{{ locationMessage }}</p>
          <button type="button" @click="apply">Volver a intentar</button>
        </div>
        <div v-else-if="!events.length" class="agenda__state">
          <h3>Aquí todavía no hay encuentros</h3>
          <p>Prueba otra disciplina, amplía las fechas o cambia la ubicación.</p>
          <button type="button" @click="clearFilters">Ver la agenda sin filtros</button>
        </div>
        <template v-else>
          <div class="agenda__grid">
            <EventTile
              v-for="(event, index) in events"
              :key="event.id"
              :event="event"
              :priority="index === 0"
            />
          </div>
          <button
            v-if="hasMore"
            class="agenda__more"
            type="button"
            :disabled="loadingMore"
            @click="load(true)"
          >
            {{ loadingMore ? 'Cargando…' : 'Descubrir más eventos' }}
            <span aria-hidden="true">↓</span>
          </button>
        </template>
      </div>
    </div>
  </section>
</template>
<style src="../styles/agenda.css"></style>
