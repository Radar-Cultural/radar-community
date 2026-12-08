<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { language, t } from '../i18n'
import { formatEventDate } from '../api/formatDate'
import { listEvents, searchPlaces, type CulturalEvent, type CulturalPlace } from '../api/radar'
import { nearbyDiscovery, type DiscoveryEvent } from '../api/discovery'
import { setPageMeta } from '../api/pageMeta'
import CulturalMap, { type MapCenter, type MapPoint } from './CulturalMap.vue'
import RequestLoader from './RequestLoader.vue'

const statuses = {
  EventScheduled: 'Programado',
  EventCancelled: 'Cancelado',
  EventPostponed: 'Pospuesto',
  EventRescheduled: 'Reprogramado',
}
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
const requestedDays = ref(30)
const requestedOrder = ref<'distance' | 'starts_at'>('starts_at')
const settings = ref<HTMLDetailsElement | null>(null)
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
let locationRun = 0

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
            event_kind: 'occurrence',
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
function closeSettings() {
  if (!settings.value) return
  settings.value.open = false
  settings.value.querySelector('summary')?.focus()
}
function applyFilters() {
  const value = Number(requestedSize.value)
  if (!Number.isInteger(value) || value < 1 || value > 100) {
    message.value = 'Elige entre 1 y 100 eventos por página del mapa.'
    return
  }
  if (
    ![7, 30, 90].includes(requestedDays.value) ||
    !['starts_at', 'distance'].includes(requestedOrder.value)
  )
    return
  const changed =
    pageSize.value !== value ||
    days.value !== requestedDays.value ||
    order.value !== requestedOrder.value
  pageSize.value = value
  days.value = requestedDays.value
  order.value = requestedOrder.value
  closeSettings()
  if (changed) void loadEvents(1)
}
function cancelFilters() {
  requestedSize.value = pageSize.value
  requestedDays.value = days.value
  requestedOrder.value = order.value
  closeSettings()
}
function stopLocating() {
  locationRun++
  locationPending.value = false
}
function togglePicking() {
  stopLocating()
  picking.value = !picking.value
  message.value = picking.value ? 'Elige un punto del mapa o busca en el centro visible.' : ''
}
function choosePoint(point: MapCenter) {
  stopLocating()
  picking.value = false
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
  if (locationPending.value) return
  if (!navigator.geolocation) {
    message.value =
      'Este navegador no ofrece ubicación. Puedes elegir un punto o buscar un recinto.'
    return
  }
  locationPending.value = true
  const run = ++locationRun
  message.value = 'Solicitando tu ubicación…'
  navigator.geolocation.getCurrentPosition(
    (position) => {
      if (!alive || run !== locationRun) return
      locationPending.value = false
      picking.value = false
      choosePoint({
        lat: Number(position.coords.latitude.toFixed(2)),
        lon: Number(position.coords.longitude.toFixed(2)),
      })
    },
    () => {
      if (!alive || run !== locationRun) return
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
  stopLocating()
  center.value = null
  picking.value = false
  message.value = ''
  void loadEvents(1)
}
watch(radius, () => {
  if (center.value) void loadEvents(1)
})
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
  ) {
    center.value = { lat, lon }
    latitude.value = lat.toFixed(5)
    longitude.value = lon.toFixed(5)
  }
  void loadEvents()
})
onUnmounted(() => {
  alive = false
  stopLocating()
  request?.abort()
  placeRequest?.abort()
})
</script>

<template>
  <section class="explore-map" aria-labelledby="map-title">
    <header class="page-width explore-map__heading">
      <div>
        <p class="flow-kicker">{{ t('La cultura en el mundo') }}</p>
        <h1 id="map-title">{{ t('Mapa cultural') }}</h1>
      </div>
      <p>
        {{
          t(
            'Busca una ciudad, usa tu ubicación o elige un punto. Abre un grupo para descubrir sus eventos.',
          )
        }}
      </p>
    </header>
    <div class="page-width">
      <div class="explore-map__toolbar">
        <form class="explore-map__search" role="search" @submit.prevent="findPlace">
          <label for="map-place">{{ t('Ciudad o recinto del catálogo') }}</label>
          <div>
            <input
              id="map-place"
              v-model="placeQuery"
              name="place"
              type="search"
              maxlength="120"
              :placeholder="t('Puebla, un museo, un teatro…')"
              autocomplete="off"
            /><button type="submit" :disabled="placeState === 'loading'">{{ t('Buscar') }}</button>
          </div>
        </form>
        <div class="explore-map__actions">
          <button type="button" :disabled="locationPending" @click="useLocation">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <circle cx="12" cy="12" r="6" />
              <path d="M12 2v4m0 12v4M2 12h4m12 0h4" /></svg
            >{{ t(locationPending ? 'Localizando…' : 'Usar mi ubicación') }}
          </button>
          <button type="button" :aria-pressed="picking" @click="togglePicking">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M12 21S5 14 5 9a7 7 0 0 1 14 0c0 5-7 12-7 12Z" />
              <circle cx="12" cy="9" r="2" /></svg
            >{{ t(picking ? 'Cancelar selección' : 'Elegir un punto') }}
          </button>
        </div>
      </div>
      <div v-if="placeState !== 'idle'" class="explore-map__places">
        <p v-if="placeState === 'loading'" role="status">{{ t('Buscando lugares…') }}</p>
        <p v-else-if="placeState === 'error'" role="alert">
          {{ t('No pudimos buscar lugares. Vuelve a intentarlo.') }}
        </p>
        <ul v-else-if="places.length">
          <li v-for="place in places" :key="place.id">
            <button type="button" @click="choosePlace(place)">
              {{ place.name }} <small>{{ place.locality }}, {{ place.country_code }}</small>
            </button>
          </li>
        </ul>
        <p v-else>{{ t('No hay recintos con coordenadas para esta búsqueda.') }}</p>
      </div>
      <div v-if="center" class="explore-map__area">
        <label for="map-radius"
          >{{ t('Buscar a menos de') }}
          <select id="map-radius" v-model.number="radius" name="radius">
            <option v-for="value in [10, 25, 50, 100, 500]" :key="value" :value="value">
              {{ value }} km
            </option>
          </select></label
        >
        <span>{{ t('Arrastra el punto para cambiar de zona.') }}</span>
        <button type="button" @click="showWorld">{{ t('Quitar punto') }}</button>
      </div>
      <details
        ref="settings"
        class="explore-map__settings"
        @keydown.esc.stop.prevent="closeSettings"
      >
        <summary>
          <span>{{ t('Ajustar búsqueda') }}</span
          ><small
            >{{ days }} {{ t('días') }} · {{ t('Hasta') }} {{ pageSize }}
            {{ t('eventos por página') }}</small
          >
        </summary>
        <form class="explore-map__filters" @submit.prevent="applyFilters">
          <label for="map-page-size"
            >{{ t('Cantidad máxima (1–100)')
            }}<input
              id="map-page-size"
              v-model.number="requestedSize"
              type="number"
              name="page_size"
              min="1"
              max="100"
              step="1"
              list="map-quantities"
              required /><datalist id="map-quantities">
              <option v-for="value in [12, 36, 60, 100]" :key="value" :value="value" /></datalist
          ></label>
          <label for="map-days"
            >{{ t('Próximas fechas')
            }}<select id="map-days" v-model.number="requestedDays" name="days">
              <option v-for="value in [7, 30, 90]" :key="value" :value="value">
                {{ value }} {{ t('días') }}
              </option>
            </select></label
          >
          <label for="map-order"
            >{{ t('Ordenar por')
            }}<select id="map-order" v-model="requestedOrder" name="order" :disabled="!center">
              <option value="starts_at">{{ t('Fecha más próxima') }}</option>
              <option value="distance">{{ t('Menor distancia') }}</option>
            </select></label
          >
          <div class="explore-map__filter-actions">
            <button type="submit">{{ t('Aplicar cambios') }}</button
            ><button type="button" @click="cancelFilters">{{ t('Cancelar') }}</button>
          </div>
        </form>
        <p class="explore-map__settings-note">
          {{
            t(
              'Los cambios se aplican juntos. El mapa muestra los eventos cargados de esta página; los demás siguen disponibles al avanzar.',
            )
          }}
        </p>
        <details class="explore-map__coordinates">
          <summary>{{ t('Buscar con coordenadas') }}</summary>
          <form @submit.prevent="chooseCoordinates">
            <label for="map-latitude"
              >{{ t('Latitud')
              }}<input
                id="map-latitude"
                v-model="latitude"
                name="latitude"
                type="number"
                min="-90"
                max="90"
                step="any"
                required /></label
            ><label for="map-longitude"
              >{{ t('Longitud')
              }}<input
                id="map-longitude"
                v-model="longitude"
                name="longitude"
                type="number"
                min="-180"
                max="180"
                step="any"
                required /></label
            ><button type="submit">{{ t('Buscar alrededor') }}</button>
          </form>
        </details>
      </details>
      <p class="explore-map__message" role="status">{{ t(message) }}</p>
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
            <p class="flow-kicker">
              {{ t(center ? 'Alrededor de tu punto' : 'Sin límite de país') }}
            </p>
            <h2 id="map-results-title">{{ t(center ? 'Cerca de aquí' : 'Por descubrir') }}</h2>
            <p v-if="state === 'ready'">
              {{ count }} {{ t(count === 1 ? 'evento' : 'eventos') }} · {{ t('Página') }}
              {{ page }} · {{ events.length }} {{ t('cargados') }}
            </p>
          </div>
          <RequestLoader v-if="state === 'loading'" :text="t('Buscando eventos publicados')" />
          <div v-else-if="state === 'error'" role="alert">
            <p>{{ t('No pudimos cargar los eventos.') }}</p>
            <button type="button" @click="loadEvents(page)">{{ t('Reintentar') }}</button>
          </div>
          <p v-else-if="!events.length" class="explore-map__empty">
            {{
              t(
                'No hay eventos en este rango. Ajusta las fechas, amplía el radio o quita el punto.',
              )
            }}
          </p>
          <ol v-else>
            <li v-for="event in events" :key="event.id">
              <button type="button" @click="showEvent(event)">
                <span class="explore-map__date">{{
                  formatEventDate(event.starts_at, event.time_zone, 'long')
                }}</span
                ><span v-if="event.event_status !== 'EventScheduled'" class="explore-map__status">{{
                  t(statuses[event.event_status])
                }}</span
                ><strong :lang="event.language_code || undefined">{{ event.title }}</strong
                ><span>{{
                  event.place?.name ||
                  t(
                    event.attendance_mode === 'OnlineEventAttendanceMode'
                      ? 'En línea'
                      : 'Sede por confirmar',
                  )
                }}</span
                ><small v-if="event.distance_km !== undefined"
                  >{{ event.distance_km.toLocaleString(language, { maximumFractionDigits: 1 }) }}
                  {{ t('km en línea recta') }}</small
                ><span class="explore-map__result-arrow" aria-hidden="true">↗</span>
              </button>
            </li>
          </ol>
          <p v-if="state === 'ready' && unmapped" class="explore-map__footnote">
            {{ unmapped }} {{ t(unmapped === 1 ? 'evento sin punto' : 'eventos sin punto') }}.
            {{ t('Puedes abrir sus detalles desde la lista.') }}
          </p>
          <nav
            v-if="state === 'ready' && (page > 1 || hasNext)"
            class="explore-map__pages"
            :aria-label="t('Páginas de eventos')"
          >
            <button type="button" :disabled="page === 1" @click="loadEvents(page - 1)">
              <span>{{ t('Anterior') }}</span>
            </button>
            <button type="button" :disabled="!hasNext" @click="loadEvents(page + 1)">
              {{ t('Siguiente') }}
            </button>
          </nav>
        </section>
      </div>
      <p class="explore-map__privacy">
        {{
          t('Los grupos reúnen eventos de esta página. La distancia es aproximada, en línea recta.')
        }}
        <a href="/agenda/">{{ t('Explorar en la agenda') }}</a>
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
        :aria-label="t('Cerrar detalles')"
        @click="closeDialog"
      >
        ×
      </button>
      <p class="flow-kicker">{{ selected.categories[0]?.name || t('Evento cultural') }}</p>
      <h2 id="peek-title" :lang="selected.language_code || undefined">{{ selected.title }}</h2>
      <p v-if="selected.event_status !== 'EventScheduled'">
        {{ t(statuses[selected.event_status]) }}
      </p>
      <p :lang="selected.language_code || undefined">{{ selected.summary }}</p>
      <dl>
        <div>
          <dt>{{ t('Cuándo') }}</dt>
          <dd>{{ formatEventDate(selected.starts_at, selected.time_zone, 'full') }}</dd>
        </div>
        <div>
          <dt>{{ t('Dónde') }}</dt>
          <dd>
            {{
              selected.place
                ? [selected.place.name, selected.place.locality, selected.place.country_code]
                    .filter(Boolean)
                    .join(', ')
                : t(
                    selected.attendance_mode === 'OnlineEventAttendanceMode'
                      ? 'En línea'
                      : 'Sede por confirmar',
                  )
            }}
          </dd>
        </div>
        <div v-if="selected.distance_km !== undefined">
          <dt>{{ t('Distancia aproximada') }}</dt>
          <dd>
            {{ selected.distance_km.toLocaleString(language, { maximumFractionDigits: 1 }) }}
            {{ t('km en línea recta') }}
          </dd>
        </div>
      </dl>
      <a class="flow-button" :href="`/eventos/${encodeURIComponent(selected.slug)}/`"
        >{{ t('Ver evento completo') }} <span aria-hidden="true">↗</span></a
      >
    </dialog>
  </section>
</template>

<style src="../styles/map-page.css"></style>
