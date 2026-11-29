<script setup lang="ts">
import { t } from '../i18n'
// Scroll pinning is explicitly requested for this story. No wheel interception; reduced motion stays in normal flow.
import { computed, onMounted, onUnmounted, ref } from 'vue'
const steps = [
  {
    title: 'Compartir',
    text: 'Una persona difusora prepara lugar, horario y fuente y envía el borrador a revisión.',
  },
  {
    title: 'Revisar',
    text: 'El equipo comprueba la información y el acceso público. Sólo después de aprobarse aparece en la agenda.',
  },
  {
    title: 'Encontrar',
    text: 'Otra persona abre el mapa, elige un punto y encuentra el evento publicado.',
  },
  {
    title: 'Conectar',
    text: 'La ficha reúne sede, hora y detalles para planear la visita. La ruta dibujada aquí es ilustrativa.',
  },
] as const
const zone = ref<HTMLElement | null>(null),
  sticky = ref<HTMLElement | null>(null)
const media = matchMedia('(prefers-reduced-motion: reduce)'),
  reduced = ref(media.matches || document.documentElement.hasAttribute('data-reduce-motion')),
  compact = ref(window.innerHeight < 650),
  progress = ref(0)
const flat = computed(() => reduced.value || compact.value)
const step = computed(() => (flat.value ? 3 : Math.min(3, Math.floor(progress.value * 4))))
const engage = computed(() =>
  flat.value ? 0 : Math.min(1, progress.value / 0.1, (1 - progress.value) / 0.1),
)
const mapScale = computed(() => 1 + (flat.value ? 0 : Math.max(0, progress.value - 0.48) * 0.3))
const traveler = computed(() => {
  const points = [
    [157, 275],
    [251, 221],
    [326, 261],
    [404, 216],
    [470, 251],
    [561, 198],
  ]
  const value = flat.value ? 5 : Math.min(5, Math.max(0, (progress.value - 0.73) / 0.25) * 5)
  const index = Math.min(4, Math.floor(value)),
    fraction = value - index
  const from = points[index]!,
    to = points[index + 1]!
  return {
    x: from[0]! + (to[0]! - from[0]!) * fraction,
    y: from[1]! + (to[1]! - from[1]!) * fraction,
  }
})
let frame = 0,
  observer: ResizeObserver | undefined
function update() {
  frame = 0
  if (flat.value || !zone.value || !sticky.value) return
  const rect = zone.value.getBoundingClientRect(),
    top = parseFloat(getComputedStyle(sticky.value).top) || 112
  const range = zone.value.offsetHeight - sticky.value.offsetHeight
  progress.value = range > 0 ? Math.min(1, Math.max(0, (top - rect.top) / range)) : 0
}
function queue() {
  if (!frame) frame = requestAnimationFrame(update)
}
function motionChange() {
  reduced.value = media.matches || document.documentElement.hasAttribute('data-reduce-motion')
  compact.value = window.innerHeight < 650
  queue()
}
function selectStep(index: number) {
  if (!zone.value || !sticky.value) return
  const top = parseFloat(getComputedStyle(sticky.value).top) || 112
  const y = scrollY + zone.value.getBoundingClientRect().top - top
  const range = zone.value.offsetHeight - sticky.value.offsetHeight
  window.scrollTo({
    top: y + Math.max(0, range) * (index === 3 ? 0.85 : index * 0.25 + 0.05),
    behavior: reduced.value ? 'instant' : 'smooth',
  })
}
onMounted(() => {
  window.addEventListener('scroll', queue, { passive: true })
  window.addEventListener('resize', motionChange)
  media.addEventListener('change', motionChange)
  window.addEventListener('radar-accessibility-change', motionChange)
  observer = new ResizeObserver(queue)
  if (zone.value) observer.observe(zone.value)
  queue()
})
onUnmounted(() => {
  cancelAnimationFrame(frame)
  observer?.disconnect()
  window.removeEventListener('scroll', queue)
  window.removeEventListener('resize', motionChange)
  media.removeEventListener('change', motionChange)
  window.removeEventListener('radar-accessibility-change', motionChange)
})
</script>
<template>
  <section
    id="mapa"
    class="route-story"
    :data-flat="flat"
    :data-step="step"
    aria-labelledby="route-story-title"
  >
    <div class="route-story__intro page-width">
      <div>
        <p class="flow-kicker">{{ t('Ruta · De compartir a encontrarse') }}</p>
        <h2 id="route-story-title">
          {{ t('Cada lugar') }}<br /><mark class="home-annotation home-annotation--coral">{{
            t('abre una ruta')
          }}</mark>
        </h2>
      </div>
      <div>
        <p>
          {{
            t(
              'De un borrador a un encuentro. Sigue el viaje de la información y descubre qué hace posible cada paso.',
            )
          }}
        </p>
        <a href="#proyecto">{{ t('Continuar sin el recorrido ↓') }}</a>
      </div>
    </div>
    <div ref="zone" class="route-story__scroll-zone">
      <div ref="sticky" class="route-story__sticky page-width">
        <div
          class="route-story__scene"
          :class="{ 'route-story__scene--immersed': engage > 0.98 }"
          :style="{ '--engage': engage, '--scene-scale': 1 + engage * 0.11 }"
        >
          <p class="route-story__caption">
            {{ t('Recorrido ilustrativo · No publica datos ni calcula rutas reales') }}
          </p>
          <div
            class="story-panel story-panel--form"
            :class="{ 'story-panel--active': step === 0 && !flat }"
            aria-hidden="true"
          >
            <div class="story-draft">
              <div class="story-draft__top">
                <span>{{ t('Compartir un evento') }}</span
                ><span>↑</span>
              </div>
              <strong>{{ t('Un nuevo encuentro') }}</strong>
              <div class="story-draft__field">
                <span>{{ t('Lugar') }}</span
                ><i></i>
              </div>
              <div class="story-draft__field">
                <span>{{ t('Horario') }}</span
                ><i></i>
              </div>
              <div class="story-draft__field">
                <span>{{ t('Fuente') }}</span
                ><i></i>
              </div>
              <span class="story-draft__send">{{ t('Enviar borrador a revisión') }}<b>↗</b></span
              ><small>{{ t('Guardar un borrador aún no lo publica') }}</small>
            </div>
          </div>
          <div
            class="story-panel story-panel--review"
            :class="{ 'story-panel--active': step === 1 && !flat }"
            aria-hidden="true"
          >
            <div class="story-receipt">
              <span>↗</span><strong>{{ t('Borrador recibido') }}</strong
              ><small>{{ t('Información para revisar') }}</small>
            </div>
            <span class="story-review__arrow">→</span>
            <div class="story-review">
              <span class="story-review__eyebrow">{{ t('Revisión editorial') }}</span
              ><strong>{{ t('Antes de compartir') }}</strong>
              <ul>
                <li><span>✓</span>{{ t('Fuente verificable') }}</li>
                <li><span>✓</span>{{ t('Lugar y horario') }}</li>
                <li><span>✓</span>{{ t('Acceso público') }}</li>
              </ul>
              <div>{{ t('Revisado → agenda pública') }}</div>
            </div>
          </div>
          <div
            class="story-panel story-panel--map"
            :class="{ 'story-panel--active': step >= 2 || flat }"
            aria-hidden="true"
          >
            <div class="route-story__world" :style="{ transform: `scale(${mapScale})` }">
              <svg viewBox="0 0 760 430" fill="none">
                <path class="route-story__ground" d="M36 220 338 47 726 247 422 416Z" />
                <g class="route-story__roads">
                  <path
                    d="m100 244 298-167M171 286 470 115M246 326 545 154M320 368 621 194M117 173 499 374M192 129 575 331M267 86 650 288"
                  />
                </g>
                <g class="route-story__blocks">
                  <path
                    d="m151 186 41-24 45 24-41 24Z M151 186v-35l41-24 45 24v35 M192 127v35 M151 151l45 24 41-24 M196 175v35"
                  />
                  <path
                    d="m271 245 41-24 46 24-42 24Z M271 245v-46l41-24 46 24v46 M312 175v46 M271 199l45 24 42-24 M316 223v46"
                  />
                  <path
                    d="m395 158 41-24 45 24-41 24Z M395 158v-54l41-24 45 24v54 M436 80v54 M395 104l45 24 41-24 M440 128v54"
                  />
                  <path
                    d="m516 221 41-24 45 24-41 24Z M516 221v-33l41-24 45 24v33 M557 164v33 M516 188l45 24 41-24 M561 212v33"
                  />
                  <path
                    d="m398 319 41-24 45 24-41 24Z M398 319v-30l41-24 45 24v30 M439 265v30 M398 289l45 24 41-24 M443 313v30"
                  />
                </g>
                <g class="route-story__park">
                  <path d="m232 141 42-25 48 25-42 25Z M553 277l42-25 47 25-42 25Z" />
                  <circle cx="274" cy="132" r="13" />
                  <path d="M274 145v14" />
                  <circle cx="596" cy="269" r="13" />
                  <path d="M596 282v14" />
                </g>
                <path class="route-story__route-base" d="m157 275 94-54 75 40 78-45 66 35 91-53" />
                <path
                  class="route-story__route"
                  pathLength="1"
                  d="m157 275 94-54 75 40 78-45 66 35 91-53"
                />
                <g class="route-story__start">
                  <circle cx="157" cy="275" r="13" />
                  <circle cx="157" cy="275" r="4" />
                </g>
                <g class="route-story__destination">
                  <ellipse cx="561" cy="198" rx="27" ry="15" />
                  <path d="M561 195c-5-10-24-26-24-43a24 24 0 0 1 48 0c0 17-19 33-24 43Z" />
                  <circle cx="561" cy="151" r="8" />
                </g>
                <g
                  class="route-story__traveler"
                  :style="{ transform: `translate(${traveler.x}px,${traveler.y}px)` }"
                >
                  <circle r="10" />
                  <circle r="3" />
                </g>
              </svg>
            </div>
            <div class="route-story__bubble">
              <span>{{ step === 2 ? '⌖' : '↗' }}</span>
              <div>
                <small>{{ t(step === 2 ? 'Elegir un punto' : 'Abrir la ficha') }}</small
                ><strong>{{
                  t(step === 2 ? 'Un evento cerca de aquí' : 'Sede, horario y detalles')
                }}</strong>
              </div>
            </div>
          </div>
        </div>
        <div class="route-story__reading">
          <div>
            <span class="route-story__number">0{{ step + 1 }}</span>
            <div>
              <h3>{{ t(steps[step]?.title || '') }}</h3>
              <p>{{ t(steps[step]?.text || '') }}</p>
            </div>
          </div>
          <a href="#proyecto" :aria-label="t('Continuar después del recorrido')">{{
            t('Continuar ↓')
          }}</a>
        </div>
        <nav v-if="!flat" class="route-story__navigation" :aria-label="t('Pasos del recorrido')">
          <button
            v-for="(item, index) in steps"
            :key="item.title"
            type="button"
            :aria-current="step === index ? 'step' : undefined"
            @click="selectStep(index)"
          >
            <span aria-hidden="true">0{{ index + 1 }}</span
            >{{ t(item.title) }}</button
          ><span>{{ t('Desplázate para seguir') }}</span>
        </nav>
      </div>
    </div>
    <ol v-if="flat" class="route-story__linear page-width">
      <li v-for="(item, index) in steps" :key="item.title">
        <span>0{{ index + 1 }}</span>
        <h3>{{ t(item.title) }}</h3>
        <p>{{ t(item.text) }}</p>
      </li>
    </ol>
  </section>
</template>
<style scoped>
.route-story {
  background: var(--surface);
  padding-top: clamp(4rem, 7vw, 7rem);
  --story-top: 7rem;
}
.route-story__intro {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 4rem;
  align-items: end;
  margin-bottom: 3rem;
}
.route-story h2 {
  font: 600 clamp(2.5rem, 4.7vw, 5rem)/1.12 var(--display);
  letter-spacing: -0.055em;
  margin: 0;
}
.route-story .home-annotation {
  color: inherit;
}
.route-story__intro > div:last-child {
  max-width: 30rem;
  justify-self: end;
}
.route-story__intro p:not(.flow-kicker) {
  margin: 0 0 1.3rem;
  color: var(--text-soft);
  line-height: 1.7;
}
.route-story__intro a {
  font-size: 0.85rem;
}
.route-story__scroll-zone {
  height: 340svh;
  position: relative;
}
.route-story__sticky {
  position: sticky;
  top: var(--story-top);
  height: calc(100svh - var(--story-top) - 1.2rem);
  min-height: 0;
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto auto;
  gap: 1.1rem;
  padding-block: 0.5rem 1rem;
}
.route-story__scene {
  position: relative;
  min-height: 0;
  isolation: isolate;
}
.route-story__scene::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  border-radius: 2rem;
  background: var(--canvas);
  transform: scaleX(var(--scene-scale));
  pointer-events: none;
}
.route-story__scene--immersed::before {
  border-radius: 0;
}
.route-story__scene::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 5;
  border: 1px solid var(--line);
  border-radius: 2rem;
  opacity: calc(1 - var(--engage));
  pointer-events: none;
}
.route-story__caption {
  position: absolute;
  top: 1.1rem;
  left: 1.5rem;
  right: 1.5rem;
  z-index: 4;
  margin: 0;
  font-size: 0.75rem;
  line-height: 1.5;
  color: var(--text-soft);
  text-align: center;
}
.story-panel {
  position: absolute;
  inset: 3.4rem 1rem 1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  opacity: 0;
  transform: translateY(16px) scale(0.97);
  transition:
    transform 360ms var(--ease-out),
    opacity 360ms var(--ease-out);
  pointer-events: none;
}
.story-panel--active {
  opacity: 1;
  transform: none;
}
.story-draft {
  width: min(100%, 23rem);
  padding: 1.5rem 1.8rem;
  border: 1px solid var(--line);
  border-radius: 1.5rem;
  background: var(--surface);
  box-shadow: var(--shadow);
  transform: rotate(-3deg);
}
.story-draft__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1rem;
  color: var(--accent-ink);
  font-size: 0.8rem;
}
.story-draft__top > span:last-child {
  font-size: 1.4rem;
}
.story-draft > strong {
  font: 600 1.5rem/1.25 var(--display);
  letter-spacing: -0.03em;
}
.story-draft__field {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 0.8rem 0;
  border-bottom: 1px solid var(--line);
  font-size: 0.8rem;
  color: var(--text-soft);
}
.story-draft__field i {
  height: 0.4rem;
  border-radius: 2rem;
  background: var(--line-strong);
  width: 60%;
  margin-inline-start: auto;
  transform-origin: left;
  transform: scaleX(0.7);
}
.story-draft__send {
  display: flex;
  gap: 1.5rem;
  justify-content: space-between;
  padding: 0.75rem 1rem;
  background: var(--coral);
  color: var(--ink);
  border-radius: 0.7rem;
  font-size: 0.8rem;
  font-weight: 600;
  margin: 1rem 0 0.65rem;
}
.story-draft small {
  font-size: 0.75rem;
  line-height: 1.5;
  color: var(--text-soft);
}
.story-panel--review {
  gap: 1.5rem;
}
.story-receipt {
  display: grid;
  gap: 0.65rem;
  width: 12rem;
  padding: 1.5rem;
  border: 1px dashed var(--line-strong);
  border-radius: 1rem;
  background: var(--surface);
  transform: rotate(-5deg);
}
.story-receipt > span {
  font-size: 2rem;
  color: var(--accent-ink);
}
.story-receipt strong {
  font: 600 1.1rem/1.4 var(--display);
}
.story-receipt small {
  font-size: 0.8rem;
  color: var(--text-soft);
}
.story-review__arrow {
  font-size: 2rem;
  color: var(--accent-ink);
}
.story-review {
  width: min(100%, 24rem);
  padding: 1.5rem 2rem;
  border: 1px solid var(--line);
  border-radius: 1.5rem;
  background: var(--surface);
  box-shadow: var(--shadow);
  transform: rotate(2deg);
}
.story-review__eyebrow {
  font-size: 0.8rem;
  color: var(--accent-ink);
}
.story-review > strong {
  display: block;
  margin-top: 0.5rem;
  font: 600 1.5rem/1.3 var(--display);
  letter-spacing: -0.03em;
}
.story-review ul {
  padding: 0;
  list-style: none;
  display: grid;
  gap: 1rem;
  font-size: 0.9rem;
  margin: 1.3rem 0;
}
.story-review li {
  display: flex;
  gap: 0.75rem;
  align-items: center;
}
.story-review li > span {
  display: grid;
  place-items: center;
  background: var(--coral);
  color: var(--ink);
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 50%;
  font-weight: 600;
}
.story-review > div {
  padding-top: 1rem;
  border-top: 1px solid var(--line);
  font-size: 0.8rem;
  color: var(--accent-ink);
}
.route-story__world {
  width: min(85%, 52rem);
  pointer-events: none;
}
.route-story__world svg {
  display: block;
  width: 100%;
  max-height: 100%;
  height: auto;
  overflow: visible;
}
.route-story__bubble {
  position: absolute;
  right: 2%;
  top: 8%;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  max-width: 15rem;
  padding: 1rem;
  border: 1px solid var(--line);
  border-radius: 1rem 1rem 1rem 0.2rem;
  background: var(--surface);
  box-shadow: var(--shadow);
}
.route-story__bubble > span {
  display: grid;
  place-items: center;
  flex: none;
  width: 2.2rem;
  height: 2.2rem;
  border-radius: 0.6rem;
  background: var(--coral);
  color: var(--ink);
  font-size: 1.3rem;
}
.route-story__bubble small {
  font-size: 0.75rem;
  color: var(--text-soft);
  display: block;
  margin-bottom: 0.3rem;
}
.route-story__bubble strong {
  font-size: 0.9rem;
  line-height: 1.4;
  display: block;
}
.route-story__reading {
  display: flex;
  gap: 1.5rem;
  align-items: center;
  justify-content: space-between;
  max-width: 75rem;
  margin-inline: auto;
  width: 100%;
  padding-top: 0.5rem;
}
.route-story__reading > div {
  display: flex;
  gap: 1rem;
  max-width: 54rem;
}
.route-story__number {
  font-size: 0.8rem;
  color: var(--accent-ink);
  padding-top: 0.25rem;
}
.route-story__reading h3 {
  margin: 0 0 0.35rem;
  font: 600 1.2rem/1.3 var(--display);
}
.route-story__reading p {
  margin: 0;
  color: var(--text-soft);
  font-size: 0.9rem;
  line-height: 1.6;
}
.route-story__reading > a {
  font-size: 0.8rem;
  min-height: 44px;
  padding: 0.8rem;
  white-space: nowrap;
}
.route-story__navigation {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  width: 100%;
  max-width: 75rem;
  margin-inline: auto;
}
.route-story__navigation button {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-height: 44px;
  padding: 0.7rem 1rem;
  border: 1px solid var(--line);
  border-radius: 0.75rem;
  background: var(--canvas);
  color: var(--text-soft);
  font-size: 0.85rem;
  text-align: start;
}
.route-story__navigation button > span {
  font-size: 0.7rem;
}
.route-story__navigation button[aria-current] {
  border-color: var(--accent-ink);
  color: var(--text);
  background: var(--surface);
}
.route-story__navigation > span {
  font-size: 0.75rem;
  color: var(--text-soft);
  max-width: 8rem;
  margin-inline-start: 0.5rem;
}
.route-story__linear {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1.5rem;
  padding: 2rem 0 4rem;
  list-style: none;
}
.route-story__linear span {
  font-size: 0.8rem;
  color: var(--accent-ink);
}
.route-story__linear h3 {
  font-size: 1.1rem;
  margin: 0.5rem 0;
}
.route-story__linear p {
  font-size: 0.9rem;
  color: var(--text-soft);
  line-height: 1.6;
}
.route-story[data-flat='true'] .route-story__scroll-zone {
  height: auto;
}
.route-story[data-flat='true'] .route-story__sticky {
  position: relative;
  top: auto;
  height: auto;
  display: block;
  padding-bottom: 1rem;
}
.route-story[data-flat='true'] .route-story__scene {
  height: 32rem;
}
.route-story[data-flat='true'] .route-story__reading {
  display: none;
}
.route-story__ground {
  fill: var(--surface);
  stroke: var(--line);
  stroke-width: 2;
}
.route-story__roads {
  stroke: var(--line);
  stroke-width: 12;
  stroke-linecap: round;
}
.route-story__blocks {
  fill: var(--canvas);
  stroke: var(--text-soft);
  stroke-width: 1.5;
  stroke-linejoin: round;
}
.route-story__park {
  fill: color-mix(in srgb, var(--amber) 14%, var(--surface));
  stroke: var(--accent-ink);
  stroke-width: 1.5;
}
.route-story__route-base {
  stroke: var(--line-strong);
  stroke-width: 5;
  stroke-linecap: round;
  stroke-dasharray: 2 9;
}
.route-story__route {
  stroke: var(--coral);
  stroke-width: 6;
  stroke-linecap: round;
  stroke-dasharray: 1;
  stroke-dashoffset: 0;
}
.route-story__start circle:first-child {
  fill: var(--surface);
  stroke: var(--text);
  stroke-width: 2;
}
.route-story__start circle:last-child {
  fill: var(--text);
}
.route-story__destination ellipse {
  fill: var(--wine);
  opacity: 0.15;
}
.route-story__destination path {
  fill: var(--coral);
  stroke: var(--ink);
  stroke-width: 2;
}
.route-story__destination circle {
  fill: var(--ink);
}
.route-story__traveler circle:first-child {
  fill: var(--text);
  stroke: var(--surface);
  stroke-width: 3;
}
.route-story__traveler circle:last-child {
  fill: var(--surface);
}

@media (max-width: 1000px) {
  .route-story__intro {
    gap: 2rem;
    grid-template-columns: 1fr 1fr;
  }
  .route-story__navigation > span {
    display: none;
  }
  .route-story__linear {
    grid-template-columns: 1fr 1fr;
  }
  .route-story__world {
    width: 95%;
  }
  .route-story__bubble {
    top: 6%;
    right: 0;
    max-width: 13rem;
  }
}
@media (max-width: 600px) {
  .route-story {
    --story-top: 6rem;
  }
  .route-story__intro {
    grid-template-columns: 1fr;
    gap: 1.5rem;
  }
  .route-story__intro > div:last-child {
    justify-self: start;
  }
  .route-story__sticky {
    height: calc(100svh - 7rem);
    gap: 0.6rem;
  }
  .route-story__scene::before,
  .route-story__scene--immersed::before {
    border-radius: 0;
  }
  .route-story__scene::after {
    border-radius: 1.2rem;
  }
  .route-story__caption {
    top: 0.9rem;
    left: 1rem;
    right: 1rem;
    font-size: 0.75rem;
  }
  .story-panel {
    inset: 3.5rem 0.25rem 0.6rem;
  }
  .story-draft {
    padding: 1rem 1.2rem;
    width: 90%;
    transform: rotate(-2deg);
  }
  .story-draft > strong {
    font-size: 1.3rem;
  }
  .story-draft__top {
    margin-bottom: 0.6rem;
  }
  .story-draft__field {
    padding: 0.65rem 0;
  }
  .story-draft__send {
    padding: 0.65rem 0.8rem;
    gap: 0.5rem;
    margin-top: 0.75rem;
  }
  .story-panel--review {
    gap: 0.75rem;
  }
  .story-receipt,
  .story-review__arrow {
    display: none;
  }
  .story-review {
    padding: 1.2rem 1.5rem;
    width: 90%;
  }
  .story-review > strong {
    font-size: 1.3rem;
  }
  .story-review ul {
    gap: 0.8rem;
    margin: 1.1rem 0;
  }
  .route-story__reading {
    align-items: start;
    gap: 0.25rem;
    min-height: 8rem;
  }
  .route-story__reading > div {
    gap: 0.6rem;
  }
  .route-story__reading p {
    font-size: 0.85rem;
  }
  .route-story__reading > a {
    padding: 0.3rem;
    font-size: 0.75rem;
  }
  .route-story__navigation {
    gap: 0.3rem;
  }
  .route-story__navigation button {
    flex-direction: column;
    gap: 0.2rem;
    align-items: start;
    padding: 0.6rem 0.5rem;
    font-size: 0.75rem;
    min-height: 54px;
  }
  .route-story__world {
    width: 100%;
    margin-top: 4rem;
  }
  .route-story__bubble {
    top: 0;
    right: 0.5rem;
    left: 0.5rem;
    max-width: none;
    padding: 0.75rem;
    border-radius: 0.8rem;
  }
  .route-story__bubble strong {
    font-size: 0.85rem;
  }
  .route-story__bubble > span {
    width: 2rem;
    height: 2rem;
  }
  .route-story__linear {
    grid-template-columns: 1fr;
  }
  .route-story[data-flat='true'] .route-story__scene {
    height: 25rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  .story-panel {
    transition: none;
  }
  .route-story__world {
    transform: none !important;
  }
  .route-story__scene::before {
    transform: none;
  }
}
</style>
