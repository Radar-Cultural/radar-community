<script setup lang="ts">
import { t } from '../i18n'
import EventSaveControl from './EventSaveControl.vue'
import { computed, defineAsyncComponent, onMounted, onUnmounted, ref } from 'vue'
import { getEvent, listEventOccurrences, type CulturalEvent } from '../api/radar'
import { setPageMeta } from '../api/pageMeta'
import { formatEventDate } from '../api/formatDate'
import EventAdmission from './EventAdmission.vue'
import EventTile from './EventTile.vue'
import RequestLoader from './RequestLoader.vue'

const EventLocationMap = defineAsyncComponent(() => import('./EventLocationMap.vue'))
const showMap = ref(false)
const props = defineProps<{ slug: string }>()
const event = ref<CulturalEvent | null>(null)
const state = ref<'loading' | 'ready' | 'missing' | 'error'>('loading')
const request = new AbortController()
const occurrences = ref<CulturalEvent[]>([]),
  occurrencesPage = ref(1),
  occurrencesNext = ref(false),
  occurrencesState = ref('idle')
const isGroup = computed(
  () => event.value?.event_kind === 'series' || event.value?.event_kind === 'festival',
)
const statuses = {
  EventScheduled: 'Programado',
  EventCancelled: 'Cancelado',
  EventPostponed: 'Pospuesto',
  EventRescheduled: 'Reprogramado',
}
async function loadOccurrences(page = 1) {
  occurrencesState.value = 'loading'
  try {
    const data = await listEventOccurrences(props.slug, page, request.signal)
    if (request.signal.aborted) return
    occurrences.value = data.results
    occurrencesPage.value = page
    occurrencesNext.value = !!data.next
    occurrencesState.value = 'ready'
  } catch {
    if (!request.signal.aborted) occurrencesState.value = 'error'
  }
}

async function load() {
  state.value = 'loading'
  try {
    event.value = await getEvent(props.slug, request.signal)
    state.value = 'ready'
    setPageMeta(event.value.title, event.value.summary)
    if (event.value.image) {
      for (const selector of ['meta[property="og:image"]', 'meta[name="twitter:image"]'])
        document.querySelector(selector)?.setAttribute('content', event.value.image.url)
      for (const selector of [
        'meta[property="og:image:width"]',
        'meta[property="og:image:height"]',
        'meta[property="og:image:type"]',
      ])
        document.querySelector(selector)?.remove()
    }
    if (isGroup.value) void loadOccurrences()
  } catch (error) {
    if (request.signal.aborted) return
    state.value =
      error instanceof Error && 'status' in error && error.status === 404 ? 'missing' : 'error'
    if (state.value === 'missing') {
      setPageMeta(
        'Evento no disponible',
        'Este evento no está disponible en Radar Cultural.',
        'noindex, follow',
      )
    }
  }
}

onMounted(() => void load())
onUnmounted(() => request.abort())
</script>

<template>
  <article class="event-page page-width">
    <a class="event-page__back" href="/agenda/">← Volver a la agenda</a>
    <RequestLoader v-if="state === 'loading'" text="Cargando el evento…" />
    <div v-else-if="state === 'error'" role="alert">
      <h1>No pudimos cargar el evento</h1>
      <EventSaveControl v-if="event" :event-id="event.id" />
      <button type="button" @click="load">Volver a intentar</button>
    </div>
    <div v-else-if="state === 'missing'">
      <h1>Este evento no está disponible</h1>
      <p>Puede haberse retirado o todavía no estar publicado.</p>
    </div>
    <template v-else-if="event">
      <p v-if="event.parent" class="event-page__parent">
        <a :href="`/eventos/${encodeURIComponent(event.parent.slug)}/`"
          >← {{ event.parent.title }}</a
        >
      </p>
      <p class="event-page__eyebrow">
        {{ t('Evento cultural') }} ·
        <a v-if="'public_url' in event.organizer" :href="event.organizer.public_url">{{
          event.organizer.name
        }}</a
        ><template v-else>{{ event.organizer.name }}</template>
      </p>
      <span class="event-page__status">{{ statuses[event.event_status] }}</span>
      <h1 :lang="event.language_code || undefined">{{ event.title }}</h1>
      <p class="event-page__summary" :lang="event.language_code || undefined">
        {{ event.summary }}
      </p>
      <p v-if="event.event_status !== 'EventScheduled'" class="event-page__notice">
        <template v-if="event.event_status === 'EventCancelled'"
          ><strong>Evento cancelado.</strong> Consulta la fuente para conocer las indicaciones de
          quien organiza.</template
        >
        <template v-else-if="event.event_status === 'EventPostponed'"
          ><strong>Evento pospuesto.</strong> La fecha puede cambiar. Confirma la información en la
          fuente antes de planear tu visita.</template
        >
        <template v-else
          ><strong>Nueva fecha.</strong> Esta ficha muestra el horario actualizado; las fechas
          anteriores se conservan más abajo.</template
        >
      </p>
      <div class="event-page__layout">
        <div class="event-page__story">
          <img
            v-if="event.image"
            loading="eager"
            decoding="async"
            fetchpriority="high"
            class="event-page__image"
            :src="event.image.url"
            :alt="`Imagen de ${event.title}`"
          />
          <nav class="event-page__jump" aria-label="En esta ficha">
            <a href="#event-about">Sobre el evento</a
            ><a v-if="event.schedule.length" href="#event-program">Programa</a
            ><a
              v-if="event.place?.latitude != null && event.place.longitude != null"
              href="#event-map"
              >Ver ubicación</a
            >
          </nav>
          <h2 id="event-about">Sobre el evento</h2>
          <p class="event-page__description" :lang="event.language_code || undefined">
            {{ event.description }}
          </p>
          <p v-if="event.image" class="event-page__credit">
            Imagen: {{ event.image.credit }} ·
            <a :href="event.image.source_url">Fuente de la imagen</a>
          </p>
          <a :href="event.source_url" target="_blank" rel="noopener noreferrer"
            >Consultar fuente del evento ↗</a
          >
          <p v-if="event.publisher" class="event-page__credit">
            {{ t('Publica:') }} <a :href="event.publisher.public_url">{{ event.publisher.name }}</a>
          </p>
          <p v-if="event.contribution_role === 'public_source'" class="event-page__credit">
            Compartido desde una fuente pública; la publicación no acredita representación de quien
            organiza.
          </p>
          <details class="event-page__data">
            <summary>Datos y procedencia</summary>
            <p>
              Consulta los datos estructurados de esta ficha y conserva su fuente al reutilizarlos.
            </p>
            <div class="event-page__data-links">
              <a :href="event.schema_url" :download="`${event.slug}.jsonld`">JSON-LD ↓</a
              ><a :href="event.rdf_url" :download="`${event.slug}.rdf`">RDF ↓</a
              ><a :href="event.calendar_url">iCalendar ↓</a>
            </div>
            <p>
              <strong>Texto:</strong>
              {{
                event.description_license === 'CC0-1.0'
                  ? 'CC0 1.0'
                  : 'Permiso registrado; consulta las condiciones de la fuente.'
              }}
              <a
                v-if="event.license_url"
                :href="event.license_url"
                target="_blank"
                rel="noopener noreferrer"
                >Condiciones de reutilización ↗</a
              >
            </p>
            <p v-if="event.image">
              <strong>Imagen:</strong> {{ event.image.credit }} · {{ event.image.license }}
            </p>
            <p>
              La disponibilidad pública no concede una licencia común sobre todas las fotografías y
              descripciones.
            </p>
          </details>
          <section v-if="event.work" class="event-page__section">
            <h2>Obra</h2>
            <h3>{{ event.work.title }}</h3>
            <p v-if="event.work.description">{{ event.work.description }}</p>
            <a :href="event.work.source_url" target="_blank" rel="noopener noreferrer"
              >Fuente de la obra ↗</a
            >
          </section>
          <section v-if="event.performers?.length" class="event-page__section">
            <h2>Artistas</h2>
            <ul>
              <li v-for="performer in event.performers" :key="performer.id">
                <a :href="performer.source_url" target="_blank" rel="noopener noreferrer">{{
                  performer.name
                }}</a>
              </li>
            </ul>
          </section>
          <section v-if="event.accessibility" class="event-page__section">
            <h2>Accesibilidad</h2>
            <p class="event-page__description">{{ event.accessibility }}</p>
          </section>
          <section v-if="event.schedule.length" class="event-page__section">
            <h2 id="event-program">Programa de esta {{ isGroup ? 'programación' : 'función' }}</h2>
            <ul class="event-page__schedule" role="list">
              <li v-for="(item, index) in event.schedule" :key="`${item.position}-${index}`">
                <h3>{{ item.title }}</h3>
                <p v-if="item.place">
                  {{ item.place.name
                  }}<span v-if="item.place.address"> · {{ item.place.address }}</span>
                </p>
                <p v-else>{{ t('Sede por confirmar') }}</p>
                <time :datetime="item.starts_at">{{
                  formatEventDate(item.starts_at, event.time_zone, 'long')
                }}</time>
                <p v-if="item.ends_at">
                  Hasta {{ formatEventDate(item.ends_at, event.time_zone, 'long') }}
                </p>
              </li>
            </ul>
          </section>
          <section v-if="event.previous_start_dates?.length" class="event-page__section">
            <h2>Fechas anteriores</h2>
            <p>Estas fechas fueron sustituidas por el horario actual.</p>
            <ul>
              <li v-for="value in event.previous_start_dates" :key="value">
                <time :datetime="value">{{ formatEventDate(value, event.time_zone, 'long') }}</time>
              </li>
            </ul>
          </section>
          <section v-if="event.links.length" class="event-page__section">
            <h2>Más información</h2>
            <ul>
              <li v-for="link in event.links" :key="link.url">
                <a :href="link.url" target="_blank" rel="noopener noreferrer">{{ link.label }}</a>
              </li>
            </ul>
          </section>
        </div>
        <aside aria-labelledby="event-practical">
          <p class="event-page__eyebrow">Para planear tu visita</p>
          <h2 id="event-practical">Lo esencial</h2>
          <dl>
            <dt>
              {{
                event.event_status === 'EventRescheduled'
                  ? 'Nueva fecha'
                  : event.event_status === 'EventPostponed'
                    ? 'Última fecha registrada'
                    : 'Cuándo'
              }}
            </dt>
            <dd class="event-page__date">
              <time :datetime="event.starts_at">{{
                formatEventDate(event.starts_at, event.time_zone, 'long')
              }}</time>
            </dd>
            <dd class="event-page__credit">
              Zona del evento: {{ event.time_zone || 'UTC (registro heredado)' }}
            </dd>
            <dt v-if="event.ends_at">Termina</dt>
            <dd v-if="event.ends_at">
              {{ formatEventDate(event.ends_at, event.time_zone, 'full') }}
            </dd>
            <dt>Dónde</dt>
            <dd>{{ event.place?.name || (event.online_url ? 'En línea' : 'Por confirmar') }}</dd>
            <dt v-if="event.place">Dirección</dt>
            <dd v-if="event.place">
              {{
                [
                  event.place.address,
                  event.place.locality,
                  event.place.region,
                  event.place.country_code,
                ]
                  .filter(Boolean)
                  .join(', ')
              }}
            </dd>
            <dt>Modalidad</dt>
            <dd>
              {{
                event.attendance_mode === 'OnlineEventAttendanceMode'
                  ? 'En línea'
                  : event.attendance_mode === 'MixedEventAttendanceMode'
                    ? 'Híbrido'
                    : 'Presencial'
              }}
            </dd>
            <dt v-if="event.location_details">Indicaciones del lugar</dt>
            <dd v-if="event.location_details">{{ event.location_details }}</dd>
            <dt v-if="!isGroup">Acceso de esta función</dt>
            <dd v-if="!isGroup"><EventAdmission :event="event" /></dd>
          </dl>
          <p v-if="isGroup" class="event-page__credit">
            Consulta las entradas, horarios y lugares de cada función. No se combinan sus precios.
          </p>
          <p v-if="event.online_url">
            <a :href="event.online_url" target="_blank" rel="noopener noreferrer"
              >Enlace del evento en línea ↗</a
            >
          </p>
          <div class="event-page__actions">
            <a class="event-page__calendar" :href="event.calendar_url">Añadir al calendario ↓</a
            ><a
              v-if="event.place?.latitude != null && event.place.longitude != null"
              href="#event-map"
              >Ver mapa del lugar ↗</a
            ><a :href="event.source_url" target="_blank" rel="noopener noreferrer"
              >Confirmar en la fuente ↗</a
            >
          </div>
        </aside>
      </div>
      <section v-if="isGroup" class="event-page__section" aria-labelledby="event-occurrences-title">
        <h2 id="event-occurrences-title">Funciones publicadas</h2>
        <p>Cada función conserva su horario, lugar, estado y entradas.</p>
        <RequestLoader
          v-if="occurrencesState === 'loading'"
          text="Consultando funciones publicadas…"
        />
        <div v-else-if="occurrencesState === 'error'" role="alert">
          <p>No se pudieron consultar las funciones.</p>
          <button type="button" @click="loadOccurrences(occurrencesPage)">
            Reintentar funciones
          </button>
        </div>
        <p v-else-if="!occurrences.length">No hay funciones publicadas en esta página.</p>
        <ul v-else class="event-page__occurrences" role="list">
          <li v-for="item in occurrences" :key="item.id">
            <EventTile :event="item" />
            <div class="event-page__admission">
              <h3>Entradas de esta función</h3>
              <EventAdmission :event="item" />
            </div>
          </li>
        </ul>
        <nav
          v-if="occurrencesPage > 1 || occurrencesNext"
          class="event-page__pagination"
          aria-label="Páginas de funciones"
        >
          <button
            type="button"
            :disabled="occurrencesPage === 1 || occurrencesState === 'loading'"
            @click="loadOccurrences(occurrencesPage - 1)"
          >
            Anterior</button
          ><span>Página {{ occurrencesPage }}</span
          ><button
            type="button"
            :disabled="!occurrencesNext || occurrencesState === 'loading'"
            @click="loadOccurrences(occurrencesPage + 1)"
          >
            Siguiente
          </button>
        </nav>
      </section>
      <section
        v-if="event.place && event.place.latitude !== null && event.place.longitude !== null"
        id="event-map"
        class="event-page__map"
      >
        <h2>Ubicación en el mapa</h2>
        <p>Al mostrar el mapa se consultan teselas de OpenStreetMap.</p>
        <button v-if="!showMap" type="button" @click="showMap = true">
          Mostrar mapa interactivo
        </button>
        <EventLocationMap
          v-else
          :lat="Number(event.place.latitude)"
          :lon="Number(event.place.longitude)"
          :label="event.title"
          :demo="event.title.startsWith('DEMO')"
        />
      </section>
    </template>
  </article>
</template>

<style scoped>
.event-page__map {
  margin-top: 4rem;
  padding: clamp(1rem, 3vw, 2rem);
  border: 1px solid var(--line);
  border-radius: 1.5rem;
  background: var(--surface);
}
.event-page {
  min-height: 70vh;
  padding-block: clamp(3rem, 5vw, 5rem) 7rem;
}
.event-page__back {
  display: inline-block;
  margin-bottom: 1.75rem;
  color: var(--text-soft);
  text-decoration: none;
}
.event-page__eyebrow {
  color: var(--accent-ink);
  font-weight: 700;
}
.event-page h1 {
  max-width: 23ch;
  margin: 0.5rem 0 1rem;
  font-family: var(--display);
  font-size: clamp(2.4rem, 4.5vw, 4.5rem);
  line-height: 1.06;
  letter-spacing: -0.06em;
}
.event-page__summary {
  max-width: 48rem;
  color: var(--text-soft);
  font-size: clamp(1.15rem, 2vw, 1.5rem);
  line-height: 1.5;
}
.event-page__image {
  width: 100%;
  max-height: 25rem;
  margin-block: 0 2rem;
  border-radius: 0.8rem;
  object-fit: contain;
}
.event-page__layout {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(19rem, 0.8fr);
  gap: clamp(2rem, 5vw, 5rem);
  margin-top: 3rem;
}
.event-page h2 {
  font-family: var(--display);
}
.event-page__description {
  white-space: pre-line;
  line-height: 1.8;
}
.event-page__credit {
  color: var(--text-soft);
  font-size: 0.85rem;
}
.event-page aside {
  align-self: start;
  padding: 1.5rem;
  border: 1px solid var(--line);
  border-radius: 0.8rem;
  background: var(--surface);
}
.event-page dl {
  display: grid;
  gap: 0.5rem;
}
.event-page dt {
  margin-top: 0.8rem;
  color: var(--text-soft);
  font-size: 0.8rem;
}
.event-page dd {
  margin: 0;
  line-height: 1.4;
}
.event-page a {
  color: inherit;
}
.event-page button {
  min-height: 44px;
  border-radius: 0.7rem;
  padding: 0.8rem 1rem;
  border: 1px solid var(--line-strong);
  color: var(--text);
  background: var(--surface);
  font: inherit;
}
.event-page__status {
  display: inline-block;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  padding: 0.4rem 0.75rem;
  margin: 1rem 0;
  font-size: 0.8rem;
  color: var(--accent-ink);
}
.event-page__section {
  margin-top: 3rem;
  line-height: 1.7;
}
.event-page__section > p {
  color: var(--text-soft);
}
.event-page__section h3 {
  font: 600 1.05rem/1.4 var(--display);
}
.event-page__schedule {
  list-style: none;
  padding: 0;
}
.event-page__schedule li {
  padding: 1rem 0;
  border-top: 1px solid var(--line);
}
.event-page__schedule p {
  margin: 0.5rem 0;
  font-size: 0.85rem;
}
.event-page__occurrences {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.5rem;
  list-style: none;
  padding: 0;
}
.event-page__occurrences > li {
  min-width: 0;
}
.event-page__admission {
  padding: 1rem;
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 1rem;
  margin-top: 0.7rem;
}
.event-page__pagination {
  display: flex;
  align-items: center;
  gap: 1rem;
  flex-wrap: wrap;
  margin-top: 1.5rem;
}
.event-page {
  overflow-wrap: anywhere;
}
@media (max-width: 800px) {
  .event-page__layout {
    grid-template-columns: 1fr;
  }
  .event-page aside {
    order: -1;
  }
  .event-page__occurrences {
    grid-template-columns: 1fr;
  }
}
.event-page__story {
  min-width: 0;
}
.event-page__jump,
.event-page__data-links {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 2rem;
}
.event-page__jump a,
.event-page__data-links a {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0.6rem 0.9rem;
  border: 1px solid var(--line);
  border-radius: 0.75rem;
  font-size: 0.82rem;
  text-decoration: none;
}
.event-page__date {
  font: 600 clamp(1.15rem, 1.7vw, 1.5rem)/1.5 var(--display);
  letter-spacing: -0.03em;
}
.event-page__actions {
  display: grid;
  gap: 0.75rem;
  margin-top: 2rem;
}
.event-page__actions a {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 48px;
  padding: 0.8rem 1rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.75rem;
  font-size: 0.86rem;
  font-weight: 650;
  text-align: center;
  text-decoration: none;
}
.event-page .event-page__calendar {
  color: var(--light-text);
  background: var(--wine);
  border-color: var(--wine);
}
.event-page__notice {
  padding: 1rem 1.25rem;
  border-left: 3px solid var(--accent-ink);
  border-radius: 0.5rem;
  background: var(--surface);
}
.event-page__data {
  margin-block: 2rem;
  padding-block: 1.2rem;
  border-block: 1px solid var(--line);
  font-size: 0.85rem;
  color: var(--text-soft);
}
.event-page__data summary {
  min-height: 44px;
  color: var(--text);
  font-weight: 700;
  cursor: pointer;
}
.event-page__data-links {
  margin: 1rem 0;
}
.event-page__data summary:focus-visible {
  outline: 3px solid var(--focus-ring);
  outline-offset: 4px;
}
</style>
