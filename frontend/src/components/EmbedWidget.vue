<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { formatEventDate } from '../api/formatDate'
import { listEvents, type CulturalEvent } from '../api/radar'
import { readWidgetConfig } from '../api/widgetConfig'
import { initTheme, useTheme } from '../composables/useTheme'
import CulturalMap from './CulturalMap.vue'
import CulturalShape from './CulturalShape.vue'
import BrandMark from './BrandMark.vue'
import RequestLoader from './RequestLoader.vue'
const config = readWidgetConfig(new URLSearchParams(location.search))
const events = ref<CulturalEvent[]>([])
const state = ref<'loading' | 'ready' | 'error'>('loading')
const selected = ref<string | null>(null)
const failedImages = ref(new Set<string>())
const { setTheme } = useTheme()
const request = new AbortController()
let media: MediaQueryList | null = null
const points = computed(() =>
  events.value.flatMap((event) => {
    const lat = Number(event.place?.latitude),
      lon = Number(event.place?.longitude)
    return event.place?.latitude != null &&
      event.place?.longitude != null &&
      Number.isFinite(lat) &&
      Number.isFinite(lon)
      ? [{ id: event.id, lat, lon, label: event.title, demo: event.title.startsWith('DEMO') }]
      : []
  }),
)
function updateTheme() {
  if (config) setTheme(config.theme === 'auto' ? (media?.matches ? 'dark' : 'light') : config.theme)
}
async function load() {
  if (!config) {
    state.value = 'error'
    return
  }
  state.value = 'loading'
  try {
    const data = await listEvents(
      {
        category: config.category,
        organizer: config.organizer,
        place: config.place,
        event_ids: config.event_ids,
        q: config.q,
        attendance_mode: (config.mode as CulturalEvent['attendance_mode']) || undefined,
        not_finished_at: new Date().toISOString(),
        to: new Date(Date.now() + config.days * 86400000).toISOString(),
        status: 'EventScheduled',
        ordering: 'starts_at',
        page_size: config.limit,
      },
      request.signal,
    )
    events.value = data.results
    state.value = 'ready'
  } catch {
    if (!request.signal.aborted) state.value = 'error'
  }
}
function selectPin(id: string) {
  selected.value = id
  document.getElementById(`widget-event-${id}`)?.scrollIntoView({
    behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    block: 'nearest',
  })
  document.querySelector<HTMLAnchorElement>(`#widget-event-${id} a`)?.focus({ preventScroll: true })
}
onMounted(() => {
  initTheme()
  media = matchMedia('(prefers-color-scheme: dark)')
  updateTheme()
  media.addEventListener('change', updateTheme)
  void load()
})
onUnmounted(() => {
  request.abort()
  media?.removeEventListener('change', updateTheme)
})
</script>

<template>
  <main
    class="embed-culture"
    :data-layout="config?.layout"
    :data-density="config?.density"
    :data-corners="config?.corners"
    :data-accent="config?.accent"
  >
    <header class="embed-culture__header">
      <BrandMark target="_blank" rel="noopener noreferrer" />
      <span>{{ config?.type === 'map' ? 'Mapa cultural' : 'Agenda cultural' }}</span>
    </header>
    <RequestLoader v-if="state === 'loading'" text="Consultando eventos publicados" />
    <div v-else-if="state === 'error'" class="embed-culture__state" role="alert">
      <p>
        {{
          config ? 'No pudimos cargar los eventos.' : 'La configuración del widget no es válida.'
        }}
      </p>
      <button v-if="config" type="button" @click="load">Reintentar</button
      ><a v-else href="/widgets/" target="_blank" rel="noopener noreferrer">Crear otro widget</a>
    </div>
    <template v-else>
      <p v-if="!events.length" class="embed-culture__state">
        No hay eventos publicados con estos filtros. Vuelve a consultar más adelante.
      </p>
      <template v-else>
        <div v-if="config?.type === 'map' && points.length" class="embed-culture__map">
          <CulturalMap
            :points="points"
            :fit-points="true"
            :selected-id="selected || undefined"
            @select="selectPin"
          />
        </div>
        <p v-else-if="config?.type === 'map'" class="embed-culture__note">
          Estos eventos no tienen coordenadas publicadas. Sus detalles están disponibles en la
          lista.
        </p>
        <ol class="embed-culture__events">
          <li v-for="event in events" :id="`widget-event-${event.id}`" :key="event.id">
            <figure v-if="config?.images && event.image && !failedImages.has(event.id)">
              <img
                decoding="async"
                fetchpriority="low"
                :src="event.image.url"
                alt=""
                loading="lazy"
                @error="failedImages.add(event.id)"
              />
              <figcaption>
                {{ event.image.credit }} · {{ event.image.license }} ·
                <a :href="event.image.source_url" target="_blank" rel="noopener noreferrer"
                  >Fuente de imagen</a
                >
              </figcaption>
            </figure>
            <div class="embed-culture__event">
              <CulturalShape
                v-if="!config?.images || !event.image || failedImages.has(event.id)"
                kind="stage"
                class="embed-culture__shape"
              />
              <div class="embed-culture__content">
                <p class="embed-culture__category">
                  {{ event.categories[0]?.name || 'Evento cultural' }}
                </p>
                <h2>
                  <a
                    :href="`/eventos/${encodeURIComponent(event.slug)}/`"
                    target="_blank"
                    rel="noopener noreferrer"
                    >{{ event.title }} <span aria-hidden="true">↗</span></a
                  >
                </h2>
                <time :datetime="event.starts_at">{{
                  formatEventDate(event.starts_at, event.time_zone, 'long')
                }}</time>
                <p v-if="config?.summary" class="embed-culture__summary">{{ event.summary }}</p>
                <p class="embed-culture__place">
                  {{
                    event.place
                      ? [event.place.name, event.place.locality, event.place.country_code]
                          .filter(Boolean)
                          .join(' · ')
                      : 'En línea'
                  }}
                </p>
                <p class="embed-culture__source">
                  Organiza: {{ event.organizer.name }} ·
                  <a :href="event.source_url" target="_blank" rel="noopener noreferrer"
                    >Fuente del evento</a
                  >
                </p>
              </div>
            </div>
          </li>
        </ol>
      </template>
    </template>
    <footer class="embed-culture__footer">
      <span>Eventos públicos y revisados · Se actualiza al cargar</span
      ><a href="/agenda/" target="_blank" rel="noopener noreferrer">Explorar la agenda ↗</a>
    </footer>
  </main>
</template>

<style scoped>
:global(html:has(.embed-culture)),
:global(body:has(.embed-culture)) {
  min-width: 0;
}
.embed-culture {
  --widget-fill: var(--coral);
  --widget-radius: 1.3rem;
  min-height: 100svh;
  background: var(--canvas);
  padding: clamp(0.85rem, 3vw, 1.5rem);
  color: var(--text);
}
.embed-culture[data-accent='wine'] {
  --widget-fill: var(--wine);
}
.embed-culture[data-accent='amber'] {
  --widget-fill: var(--amber);
}
.embed-culture[data-corners='soft'] {
  --widget-radius: 0.5rem;
}
.embed-culture__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding-bottom: 1.25rem;
  border-bottom: 3px solid var(--widget-fill);
}
.embed-culture__header > a {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  text-decoration: none;
}
.embed-culture__header svg {
  width: 2rem;
  height: 2rem;
}
.embed-culture__header strong {
  font: 600 clamp(1rem, 3vw, 1.3rem) var(--display);
  letter-spacing: -0.05em;
}
.embed-culture__header > span,
.embed-culture__note {
  font-size: 0.75rem;
  color: var(--text-soft);
}
.embed-culture__events {
  display: grid;
  list-style: none;
  padding: 0;
  margin: 1rem 0 0;
  gap: 0.8rem;
}
.embed-culture[data-layout='grid'] .embed-culture__events {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 17rem), 1fr));
}
.embed-culture__events li {
  min-width: 0;
  padding: 1.25rem;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--widget-radius);
}
.embed-culture__event {
  display: flex;
  gap: 1rem;
  align-items: start;
}
.embed-culture__shape {
  width: 3rem;
  height: 3rem;
  flex: none;
}
.embed-culture__content {
  min-width: 0;
  flex: 1;
}
.embed-culture__category {
  margin: 0 0 0.6rem;
  font-size: 0.7rem;
  color: var(--accent-ink);
}
.embed-culture h2 {
  margin: 0 0 0.8rem;
  font: 600 clamp(1rem, 3vw, 1.25rem)/1.35 var(--display);
  letter-spacing: -0.035em;
  overflow-wrap: anywhere;
}
.embed-culture h2 a {
  text-decoration: none;
}
.embed-culture time {
  display: block;
  color: var(--accent-ink);
  font-size: 0.8rem;
  line-height: 1.5;
}
.embed-culture__summary,
.embed-culture__place {
  color: var(--text-soft);
  font-size: 0.9rem;
  line-height: 1.5;
}
.embed-culture__source,
.embed-culture__footer {
  color: var(--text-soft);
  font-size: 0.75rem;
  line-height: 1.5;
}
.embed-culture__footer {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: center;
  justify-content: space-between;
  margin-top: 1.5rem;
  padding-top: 1rem;
  border-top: 1px solid var(--line);
}
.embed-culture__footer a {
  color: var(--accent-ink);
}
.embed-culture figure {
  margin: 0 0 1rem;
}
.embed-culture img {
  width: 100%;
  max-height: 16rem;
  object-fit: contain;
  border-radius: calc(var(--widget-radius) / 2);
}
.embed-culture figcaption {
  padding-top: 0.5rem;
  color: var(--text-soft);
  font-size: 0.75rem;
  line-height: 1.5;
}
.embed-culture__map {
  height: 26rem;
  margin-block: 1rem;
  border: 1px solid var(--line);
  border-radius: var(--widget-radius);
  overflow: hidden;
}
.embed-culture__map :deep(.cultural-map) {
  border-radius: var(--widget-radius);
}
.embed-culture__state {
  padding: 3rem 1rem;
  color: var(--text-soft);
  line-height: 1.6;
}
.embed-culture__state button {
  min-height: 44px;
  padding: 0.5rem 1rem;
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--line-strong);
  border-radius: 0.6rem;
}
.embed-culture[data-density='compact'] .embed-culture__events li {
  padding: 0.8rem;
}
.embed-culture[data-density='compact'] .embed-culture__shape {
  display: none;
}
@media (max-width: 420px) {
  .embed-culture__shape {
    width: 2rem;
    height: 2rem;
  }
  .embed-culture__event {
    gap: 0.75rem;
  }
  .embed-culture__events li {
    padding: 1rem;
  }
}
</style>
