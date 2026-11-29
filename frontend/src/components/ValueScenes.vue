<script setup lang="ts">
import { t } from '../i18n'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import type { CulturalEvent } from '../api/radar'
import { formatEventDate } from '../api/formatDate'
import { backendPortal } from '../api/links'
import RequestLoader from './RequestLoader.vue'
const props = defineProps<{ events: CulturalEvent[]; state: 'loading' | 'ready' | 'error' }>()
defineEmits<{ retry: [] }>()
const selected = ref<'date' | 'place' | 'source'>('date'),
  destination = ref<'agenda' | 'map' | 'site'>('agenda')
const root = ref<HTMLElement | null>(null),
  visible = ref(false)
const event = computed(() => props.events[0])
const detailUrl = computed(() =>
  event.value ? `/eventos/${encodeURIComponent(event.value.slug)}/` : '/agenda/',
)
const facts = [
  { key: 'date', name: 'Horario' },
  { key: 'place', name: 'Lugar' },
  { key: 'source', name: 'Fuente' },
] as const
const outputs = [
  { key: 'agenda', name: 'En la agenda' },
  { key: 'map', name: 'En el mapa' },
  { key: 'site', name: 'En tu sitio' },
] as const
let observer: IntersectionObserver | undefined
onMounted(() => {
  observer = new IntersectionObserver(
    ([entry]) => {
      if (entry?.isIntersecting) {
        visible.value = true
        observer?.disconnect()
      }
    },
    { threshold: 0.1 },
  )
  if (root.value) observer.observe(root.value)
})
onUnmounted(() => observer?.disconnect())
</script>
<template>
  <div ref="root" class="value-scenes" :class="{ 'value-scenes--visible': visible }">
    <section id="proyecto" class="home-section value-context" aria-labelledby="value-context-title">
      <div class="page-width value-context__grid">
        <div class="value-copy">
          <p class="flow-kicker">{{ t('Para elegir tu próximo encuentro') }}</p>
          <h2 id="value-context-title">
            {{ t('El plan empieza') }} <br />{{ t('con') }}
            <mark class="home-annotation home-annotation--coral">{{ t('buen contexto') }} </mark>
          </h2>
          <p>
            {{
              t(
                'Una hora que puedes entender desde donde estás. Un lugar que puedes ubicar. Una fuente que puedes consultar. La ficha reúne lo necesario para decidir.',
              )
            }}
          </p>
          <div
            class="value-context__choices"
            :aria-label="t('Explorar la información de una ficha')"
          >
            <button
              v-for="fact in facts"
              :key="fact.key"
              type="button"
              :aria-pressed="selected === fact.key"
              @click="selected = fact.key"
            >
              {{ t(fact.name) }} <span aria-hidden="true">↗</span>
            </button>
          </div>
          <p class="value-context__hint">
            {{
              t('Selecciona un dato para ver cómo aparece en una publicación real del catálogo.')
            }}
          </p>
        </div>
        <div class="event-passport" :data-fact="selected">
          <div class="event-passport__edge" aria-hidden="true"><i></i><i></i><i></i></div>
          <RequestLoader v-if="state === 'loading'" text="Abriendo una ficha…" />
          <div v-else-if="state === 'error'" class="value-state" role="alert">
            <p>{{ t('No se pudo abrir la ficha') }}</p>
            <button type="button" @click="$emit('retry')">{{ t('Volver a intentar') }}</button>
          </div>
          <template v-else-if="event">
            <p class="event-passport__category">
              {{ event.categories[0]?.name || 'Evento cultural'
              }}<span v-if="event.title.startsWith('DEMO')">{{ t('DEMO') }} </span>
            </p>
            <h3>{{ event.title }}</h3>
            <div :key="selected" class="event-passport__fact" aria-live="polite" aria-atomic="true">
              <template v-if="selected === 'date'">
                <span class="event-passport__symbol" aria-hidden="true">◷</span
                ><span>{{ t('En tu zona horaria') }} </span
                ><strong>{{
                  formatEventDate(event.starts_at, event.time_zone, 'long')
                }}</strong> </template
              ><template v-else-if="selected === 'place'">
                <svg viewBox="0 0 60 60" fill="none" aria-hidden="true">
                  <path
                    d="M30 53S11 34 11 23a19 19 0 0 1 38 0c0 11-19 30-19 30Z"
                    stroke="currentColor"
                    stroke-width="3"
                  />
                  <circle cx="30" cy="23" r="6" fill="var(--coral)" /></svg
                ><span>{{ event.place ? 'Sede de esta función' : 'Modalidad' }}</span
                ><strong>{{
                  event.place
                    ? [event.place.name, event.place.locality, event.place.country_code]
                        .filter(Boolean)
                        .join(' · ')
                    : 'En línea'
                }}</strong> </template
              ><template v-else>
                <span class="event-passport__symbol" aria-hidden="true">↗</span
                ><span>{{ t('Procedencia de la publicación') }} </span
                ><strong>{{ t('Información con fuente') }} </strong
                ><a
                  v-if="event.source_url"
                  :href="event.source_url"
                  target="_blank"
                  rel="noopener noreferrer"
                  >{{ t('Consultar fuente original ↗') }}
                </a>
                <p v-else>{{ t('La ficha no incluye un enlace de fuente.') }}</p>
              </template>
            </div>
            <a class="event-passport__detail" :href="detailUrl"
              >{{ t('Abrir ficha completa') }} <span aria-hidden="true">↗</span></a
            >
          </template>
          <div v-else class="value-state">
            <p>{{ t('Las fichas aparecerán cuando haya eventos publicados') }}</p>
            <a href="/publicar/">{{ t('Compartir un evento ↗') }} </a>
          </div>
        </div>
      </div>
    </section>
    <section id="datos" class="home-section value-network" aria-labelledby="value-network-title">
      <div class="page-width">
        <div class="value-network__heading">
          <div>
            <p class="flow-kicker">{{ t('La información conecta') }}</p>
            <h2 id="value-network-title">
              {{ t('Un evento') }} <br /><span>{{ t('muchas formas de encontrarlo') }} </span>
            </h2>
          </div>
          <p>
            {{
              t(
                'La misma publicación aprobada puede estar en la agenda, en un mapa o en tu web. Cada vista conserva su origen y consulta los cambios al cargar.',
              )
            }}
          </p>
        </div>
        <div class="value-network__stage">
          <div class="value-network__source">
            <span aria-hidden="true">↗</span><strong>{{ t('Una ficha en Radar') }} </strong>
            <p>{{ t('Con identidad y procedencia') }}</p>
          </div>
          <div class="value-network__path" aria-hidden="true"><i></i><i></i><i></i></div>
          <div class="value-network__outputs">
            <button
              v-for="output in outputs"
              :key="output.key"
              type="button"
              :aria-pressed="destination === output.key"
              @click="destination = output.key"
            >
              {{ t(output.name) }}<span aria-hidden="true">↗</span>
            </button>
          </div>
          <div :key="destination" class="value-network__preview" aria-live="polite">
            <template v-if="destination === 'agenda'">
              <small>{{ t('Descubrir') }} </small>
              <h3>{{ t('Entre otros encuentros culturales') }}</h3>
              <p>
                {{
                  t(
                    'Busca por disciplina, fechas o lugar. Con una cuenta, puedes orientar el descubrimiento con tus gustos.',
                  )
                }}
              </p>
              <a href="/agenda/">{{ t('Explorar la agenda ↗') }} </a> </template
            ><template v-else-if="destination === 'map'">
              <small>{{ t('Ubicar') }} </small>
              <h3>{{ t('Desde el punto que elijas') }}</h3>
              <p>
                {{
                  t(
                    'Concede ubicación o coloca un punto. Tiempo y distancia se filtran por separado; los eventos en línea también tienen su lugar en la agenda.',
                  )
                }}
              </p>
              <a href="/mapa/">{{ t('Abrir el mapa ↗') }} </a> </template
            ><template v-else>
              <small>{{ t('Compartir') }} </small>
              <h3>{{ t('Una agenda dentro de tu web') }}</h3>
              <p>
                {{
                  t(
                    'Elige eventos, filtros y aspecto. Copia el widget y conserva el acceso a las fuentes y a cada ficha completa.',
                  )
                }}
              </p>
              <a href="/widgets/">{{ t('Configurar un widget ↗') }} </a>
            </template>
          </div>
        </div>
        <div class="value-network__footer">
          <p>
            {{
              t(
                'Para desarrolladores: JSON, JSON-LD, RDF e iCalendar. Revalida las fichas y respeta sus licencias y retiradas.',
              )
            }}
          </p>
          <a :href="backendPortal">{{ t('Conocer la API ↗') }} </a>
        </div>
      </div>
    </section>
  </div>
</template>
<style scoped>
.value-context {
  background: var(--surface);
}
.value-context__grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 0.95fr);
  gap: clamp(3rem, 7vw, 8rem);
  align-items: center;
}
.value-copy h2,
.value-network h2 {
  font: 600 clamp(2.3rem, 4.8vw, 5rem)/1.13 var(--display);
  letter-spacing: -0.05em;
  margin: 0;
}
.value-copy > p:not(.flow-kicker) {
  color: var(--text-soft);
  font-size: 1.05rem;
  line-height: 1.75;
  max-width: 36rem;
  margin: 1.7rem 0;
}
.value-copy .home-annotation {
  color: inherit;
}
.value-context__choices {
  display: flex;
  gap: 0.65rem;
  flex-wrap: wrap;
}
.value-context__choices button {
  display: flex;
  gap: 1.5rem;
  align-items: center;
  min-height: 44px;
  padding: 0.75rem 1rem;
  border: 1px solid var(--line-strong);
  border-radius: 3rem;
  background: var(--surface);
  font-size: 0.85rem;
}
.value-context__choices button[aria-pressed='true'] {
  background: var(--text);
  color: var(--canvas);
}
.value-copy p.value-context__hint {
  font-size: 0.8rem;
  max-width: 27rem;
  margin-top: 1.2rem;
}
.event-passport {
  position: relative;
  min-width: 0;
  min-height: 32rem;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: clamp(1.5rem, 3vw, 3rem);
  border: 1px solid var(--line);
  border-radius: 2rem;
  background: var(--canvas);
  box-shadow: var(--shadow);
  transform: rotate(2deg);
  isolation: isolate;
}
.event-passport__edge {
  position: absolute;
  top: -1rem;
  left: 2rem;
  display: flex;
  gap: 0.4rem;
}
.event-passport__edge i {
  display: block;
  width: 2rem;
  height: 2rem;
  border-radius: 0.4rem;
  background: var(--coral);
}
.event-passport__edge i:nth-child(2) {
  background: var(--amber);
  border-radius: 50%;
}
.event-passport__edge i:nth-child(3) {
  background: var(--wine);
  border-radius: 100% 0 0 0;
}
.event-passport__category {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  color: var(--accent-ink);
  font-size: 0.8rem;
  margin: 0 0 1.2rem;
}
.event-passport__category > span {
  font-size: 0.75rem;
  padding: 0.2rem 0.5rem;
  border: 1px solid var(--line-strong);
  border-radius: 2rem;
}
.event-passport h3 {
  font: 600 clamp(1.5rem, 2.6vw, 2.4rem)/1.25 var(--display);
  letter-spacing: -0.035em;
  margin: 0 0 1rem;
  overflow-wrap: anywhere;
}
.event-passport__fact {
  display: grid;
  gap: 0.7rem;
  align-content: start;
  min-height: 14rem;
  padding-block: 1.5rem;
  color: var(--text);
}
.event-passport__fact > span:not(.event-passport__symbol) {
  font-size: 0.8rem;
  color: var(--text-soft);
}
.event-passport__fact > strong {
  font-size: 1.1rem;
  line-height: 1.6;
  overflow-wrap: anywhere;
  font-weight: 600;
  max-width: 23rem;
}
.event-passport__symbol {
  display: block;
  font-size: 2.7rem;
  line-height: 1;
  color: var(--accent-ink);
}
.event-passport__fact > svg {
  width: 3rem;
  height: 3rem;
  color: var(--accent-ink);
}
.event-passport__fact > a {
  justify-self: start;
  font-size: 0.85rem;
  color: var(--accent-ink);
}
.event-passport__detail {
  margin-top: auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding-top: 1rem;
  border-top: 1px solid var(--line);
  font-weight: 600;
  font-size: 0.85rem;
  text-decoration: none;
  min-height: 44px;
}
.value-state {
  padding-block: 2rem;
  display: grid;
  gap: 1rem;
}
.value-state button {
  justify-self: start;
  padding: 0.7rem 1rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.7rem;
  background: var(--surface);
  min-height: 44px;
}
.value-network__heading {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 0.7fr);
  gap: 4rem;
  align-items: end;
  margin-bottom: 3rem;
}
.value-network h2 > span {
  color: var(--accent-ink);
}
.value-network__heading > p {
  color: var(--text-soft);
  line-height: 1.75;
  margin: 0;
  max-width: 30rem;
}
.value-network__stage {
  display: grid;
  grid-template-columns: minmax(0, 0.8fr) 5rem minmax(0, 0.85fr) minmax(0, 1.1fr);
  align-items: center;
  gap: 1rem;
  padding: clamp(1.5rem, 3vw, 3rem);
  background: var(--wine);
  color: var(--light-text);
  border-radius: 2rem;
  isolation: isolate;
}
.value-network__source {
  padding: 1.5rem;
  border: 1px solid rgb(247 245 240/0.35);
  border-radius: 1.2rem;
}
.value-network__source > span {
  font-size: 2.2rem;
}
.value-network__source strong {
  display: block;
  font-family: var(--display);
  font-size: 1.15rem;
  line-height: 1.4;
  margin: 0.5rem 0;
}
.value-network__source p {
  font-size: 0.8rem;
  line-height: 1.6;
  margin: 0;
}
.value-network__path {
  height: 10rem;
  position: relative;
  pointer-events: none;
}
.value-network__path::before {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: 50%;
  height: 1px;
  background: rgb(247 245 240/0.5);
}
.value-network__path i {
  position: absolute;
  right: 0;
  left: 50%;
  top: 50%;
  height: 1px;
  transform-origin: left;
  background: rgb(247 245 240/0.5);
}
.value-network__path i:first-child {
  transform: rotate(-55deg);
  width: 5rem;
}
.value-network__path i:last-child {
  transform: rotate(55deg);
  width: 5rem;
}
.value-network__outputs {
  display: grid;
  gap: 0.75rem;
  z-index: 1;
}
.value-network__outputs button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  min-height: 54px;
  padding: 0.85rem 1rem;
  border: 1px solid rgb(247 245 240/0.4);
  border-radius: 0.8rem;
  background: var(--wine);
  color: var(--light-text);
  font-size: 0.85rem;
  text-align: start;
}
.value-network__outputs button[aria-pressed='true'] {
  background: var(--light-text);
  color: var(--ink);
}
.value-network__stage :focus-visible {
  outline-color: var(--light-text);
}
.value-network__preview {
  border-inline-start: 1px solid rgb(247 245 240/0.3);
  padding-inline-start: 1.5rem;
  min-height: 17rem;
  display: flex;
  flex-direction: column;
  align-items: start;
}
.value-network__preview small {
  font-size: 0.75rem;
}
.value-network__preview h3 {
  font: 600 clamp(1.15rem, 1.6vw, 1.6rem)/1.35 var(--display);
  letter-spacing: -0.025em;
  margin: 1rem 0;
}
.value-network__preview p {
  font-size: 0.85rem;
  line-height: 1.65;
  margin: 0 0 1.5rem;
}
.value-network__preview a {
  margin-top: auto;
  font-size: 0.85rem;
  padding-block: 0.5rem;
  min-height: 44px;
}
.value-network__footer {
  display: flex;
  justify-content: space-between;
  gap: 2rem;
  align-items: start;
  margin-top: 1.5rem;
  color: var(--text-soft);
  font-size: 0.8rem;
  line-height: 1.7;
}
.value-network__footer p {
  max-width: 43rem;
  margin: 0;
}
.value-network__footer a {
  color: var(--text);
  white-space: nowrap;
  min-height: 44px;
  padding-block: 0.5rem;
}
.value-scenes--visible .event-passport {
  animation: passport-enter 900ms var(--ease-out) both;
}
@keyframes value-detail-enter {
  from {
    opacity: 0;
    transform: translateY(5px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}
.event-passport__fact,
.value-network__preview {
  animation: value-detail-enter 320ms var(--ease-out);
}
@keyframes passport-enter {
  from {
    transform: translateY(24px) rotate(5deg);
    opacity: 0.3;
  }
  to {
    transform: rotate(2deg);
    opacity: 1;
  }
}
@media (max-width: 1100px) {
  .value-context__grid {
    gap: 3rem;
    grid-template-columns: 1fr 1fr;
  }
  .value-network__stage {
    grid-template-columns: 1fr 4rem 1fr;
  }
  .value-network__preview {
    grid-column: 1/-1;
    border-inline-start: 0;
    border-top: 1px solid rgb(247 245 240/0.3);
    padding: 1.5rem 0 0;
    min-height: 12rem;
  }
  .value-network__heading {
    gap: 2rem;
    grid-template-columns: 1fr 1fr;
  }
}
@media (max-width: 700px) {
  .value-context__grid,
  .value-network__heading {
    grid-template-columns: 1fr;
    gap: 2.5rem;
  }
  .event-passport {
    min-height: 29rem;
    transform: none;
    border-radius: 1.5rem;
  }
  .value-network__stage {
    grid-template-columns: 1fr;
    padding: 1.5rem;
    border-radius: 1.5rem;
  }
  .value-network__source {
    padding: 1.2rem;
  }
  .value-network__source > span {
    display: none;
  }
  .value-network__path {
    display: none;
  }
  .value-network__outputs {
    margin-block: 0.5rem;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.5rem;
  }
  .value-network__outputs button {
    display: block;
    font-size: 0.8rem;
    padding: 0.7rem;
    min-height: 65px;
  }
  .value-network__outputs button > span {
    display: block;
    margin-top: 0.4rem;
  }
  .value-network__preview {
    min-height: 17rem;
  }
  .value-network__footer {
    flex-direction: column;
    gap: 0.5rem;
  }
  .value-scenes--visible .event-passport,
  .event-passport__fact,
  .value-network__preview {
    animation: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .value-scenes--visible .event-passport,
  .event-passport__fact,
  .value-network__preview {
    animation: none;
  }
}
</style>
