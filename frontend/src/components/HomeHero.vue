<script setup lang="ts">
import { t } from '../i18n'
import { computed, onMounted, onUnmounted, ref, watch, nextTick } from 'vue'
import type { CulturalEvent } from '../api/radar'
import EventTile from './EventTile.vue'
import RequestLoader from './RequestLoader.vue'
const props = defineProps<{
  events: CulturalEvent[]
  state: 'loading' | 'ready' | 'error'
  selection?: string
}>()
defineEmits<{ retry: [] }>()
const viewport = ref<HTMLElement | null>(null),
  group = ref<HTMLElement | null>(null)
const canPrevious = ref(false),
  canNext = ref(false),
  dragging = ref(false)
const media = matchMedia('(prefers-reduced-motion: reduce)'),
  reduced = ref(media.matches || document.documentElement.hasAttribute('data-reduce-motion'))
const cards = computed(() => props.events.slice(0, 8))
let resize: ResizeObserver | undefined
let pointer: { id: number; x: number; y: number; scroll: number } | undefined
let suppressClick = false
let clickTimer: ReturnType<typeof setTimeout> | undefined
function measure() {
  const element = viewport.value
  canPrevious.value = !!element && element.scrollLeft > 2
  canNext.value = !!element && element.scrollLeft + element.clientWidth < element.scrollWidth - 2
}
function motionChange() {
  reduced.value = media.matches || document.documentElement.hasAttribute('data-reduce-motion')
}
function move(direction: number) {
  const element = viewport.value
  if (!element) return
  const card = group.value?.firstElementChild as HTMLElement | null
  const gap = group.value ? parseFloat(getComputedStyle(group.value).columnGap) || 0 : 0
  element.scrollBy({
    left: direction * ((card?.offsetWidth || element.clientWidth * 0.8) + gap),
    behavior: reduced.value ? 'instant' : 'smooth',
  })
}
function keydown(event: KeyboardEvent) {
  if (event.target !== viewport.value) return
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight')
    move(event.key === 'ArrowLeft' ? -1 : 1)
  else
    viewport.value?.scrollTo({
      left: event.key === 'Home' ? 0 : viewport.value.scrollWidth,
      behavior: reduced.value ? 'instant' : 'smooth',
    })
}
function pointerdown(event: PointerEvent) {
  if (event.pointerType !== 'mouse' || event.button !== 0 || !viewport.value) return
  if ((event.target as HTMLElement).closest('button, input, select, summary, textarea')) return
  suppressClick = false
  clearTimeout(clickTimer)
  pointer = {
    id: event.pointerId,
    x: event.clientX,
    y: event.clientY,
    scroll: viewport.value.scrollLeft,
  }
}
function pointermove(event: PointerEvent) {
  if (!pointer || event.pointerId !== pointer.id || !viewport.value) return
  if (!(event.buttons & 1)) {
    pointer = undefined
    dragging.value = false
    return
  }
  const dx = event.clientX - pointer.x,
    dy = event.clientY - pointer.y
  if (!dragging.value && (Math.abs(dx) < 7 || Math.abs(dx) < Math.abs(dy))) return
  dragging.value = true
  if (!viewport.value.hasPointerCapture(event.pointerId))
    viewport.value.setPointerCapture(event.pointerId)
  event.preventDefault()
  viewport.value.scrollLeft = pointer.scroll - dx
}
function pointerleave() {
  if (!dragging.value) pointer = undefined
}
function pointerup(event: PointerEvent) {
  if (!pointer || event.pointerId !== pointer.id) return
  pointer = undefined
  suppressClick = dragging.value
  dragging.value = false
  if (viewport.value?.hasPointerCapture(event.pointerId))
    viewport.value.releasePointerCapture(event.pointerId)
  if (suppressClick)
    clickTimer = setTimeout(() => {
      suppressClick = false
    }, 350)
}
function click(event: MouseEvent) {
  if (!suppressClick) return
  event.preventDefault()
  event.stopImmediatePropagation()
  suppressClick = false
}
watch(
  [cards, group, () => props.state],
  async () => {
    await nextTick()
    resize?.disconnect()
    if (viewport.value) {
      resize?.observe(viewport.value)
      viewport.value.scrollLeft = 0
    }
    if (group.value) resize?.observe(group.value)
    measure()
  },
  { flush: 'post' },
)
onMounted(() => {
  resize = new ResizeObserver(measure)
  if (viewport.value) resize.observe(viewport.value)
  if (group.value) resize.observe(group.value)
  media.addEventListener('change', motionChange)
  window.addEventListener('radar-accessibility-change', motionChange)
  measure()
})
onUnmounted(() => {
  clearTimeout(clickTimer)
  resize?.disconnect()
  media.removeEventListener('change', motionChange)
  window.removeEventListener('radar-accessibility-change', motionChange)
})
</script>

<template>
  <section class="culture-hero" aria-labelledby="home-title">
    <div class="page-width culture-hero__intro">
      <span class="culture-hero__shape" aria-hidden="true"><i></i><i></i><i></i></span>
      <h1 id="home-title">
        {{ t('La cultura está') }}<br /><span>{{ t('en todas partes') }}</span>
      </h1>
      <p>
        {{
          t(
            'Encuentra un concierto, una exposición o una nueva forma de mirar. Eventos públicos, fuentes verificables y un mundo por descubrir.',
          )
        }}
      </p>
      <div class="culture-hero__actions">
        <a class="home-action home-action--solid" href="/agenda/"
          >{{ t('Encuentra tu próximo plan') }}<span aria-hidden="true">↗</span></a
        ><a class="culture-hero__map" href="/mapa/"
          >{{ t('Explorar el mapa') }}<span aria-hidden="true">⌖</span></a
        >
      </div>
    </div>
    <div class="culture-hero__showcase">
      <div class="page-width culture-hero__head">
        <div class="culture-hero__heading">
          <h2>{{ t('En el radar') }}</h2>
          <p v-if="state === 'ready'">{{ selection || t('Eventos del catálogo público') }}</p>
        </div>
        <div v-if="cards.length && state === 'ready'" class="culture-hero__controls">
          <button
            type="button"
            aria-controls="home-events"
            :aria-label="t('Ver eventos anteriores')"
            :disabled="!canPrevious"
            @click="move(-1)"
          >
            <span aria-hidden="true">←</span>
          </button>
          <button
            type="button"
            aria-controls="home-events"
            :aria-label="t('Ver eventos siguientes')"
            :disabled="!canNext"
            @click="move(1)"
          >
            <span aria-hidden="true">→</span>
          </button>
        </div>
      </div>
      <slot name="location"></slot>
      <div v-if="state === 'loading'" class="page-width culture-hero__state">
        <RequestLoader text="Abriendo la cartelera…" />
      </div>
      <div v-else-if="state === 'error'" class="page-width culture-hero__state" role="alert">
        <p>{{ t('No pudimos abrir la cartelera') }}</p>
        <button type="button" @click="$emit('retry')">{{ t('Volver a intentar') }}</button>
      </div>
      <div v-else-if="!cards.length" class="page-width culture-hero__state">
        <p>
          {{
            t(
              'El próximo encuentro está por llegar. Los eventos aparecerán cuando estén verificados.',
            )
          }}
        </p>
        <a href="/publicar/">{{ t('Compartir un evento ↗') }}</a>
      </div>
      <div
        id="home-events"
        ref="viewport"
        class="culture-hero__viewport"
        :hidden="state !== 'ready' || !cards.length"
        :data-reduced="reduced"
        :data-dragging="dragging"
        tabindex="0"
        role="region"
        :aria-label="t('Eventos públicos para descubrir. Desliza o usa las flechas.')"
        @scroll="measure"
        @keydown="keydown"
        @pointerdown="pointerdown"
        @pointermove="pointermove"
        @pointerleave="pointerleave"
        @pointerup="pointerup"
        @pointercancel="pointerup"
        @lostpointercapture="pointerup"
        @click.capture="click"
        @dragstart.prevent
      >
        <ul v-if="cards.length" ref="group" class="culture-hero__rail" role="list">
          <li v-for="(event, index) in cards" :key="event.id">
            <EventTile :event="event" :priority="index === 0" />
          </li>
        </ul>
      </div>
      <div v-if="cards.length" class="page-width culture-hero__agenda">
        <a href="/agenda/">{{ t('Toda la agenda ↗') }}</a>
      </div>
    </div>
  </section>
</template>

<style scoped>
.culture-hero {
  padding-top: clamp(2.5rem, 6vw, 6rem);
}
.culture-hero__intro {
  text-align: center;
  position: relative;
}
.culture-hero__intro h1 {
  margin: 0 auto;
  max-width: 19ch;
  font: 600 clamp(3rem, 6.6vw, 6.5rem)/1.1 var(--display);
  letter-spacing: -0.055em;
  text-wrap: balance;
}
.culture-hero__intro h1 span {
  color: var(--accent-ink);
}
.culture-hero__intro > p {
  max-width: 36rem;
  margin: 1.5rem auto 0;
  color: var(--text-soft);
  font-size: clamp(1rem, 1.5vw, 1.15rem);
  line-height: 1.7;
}
.culture-hero__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: center;
  gap: 1.5rem;
  margin-top: 2rem;
}
.culture-hero__actions .home-action {
  border-radius: 3rem;
}
.culture-hero__map {
  display: inline-flex;
  gap: 1rem;
  align-items: center;
  padding: 0.8rem 0.5rem;
  font-size: 0.9rem;
  font-weight: 700;
  text-decoration: none;
}
.culture-hero__shape {
  display: inline-flex;
  gap: 0.25rem;
  margin-bottom: 1.3rem;
  pointer-events: none;
}
.culture-hero__shape i {
  width: 0.7rem;
  height: 0.7rem;
  background: var(--coral);
  border-radius: 50%;
}
.culture-hero__shape i:nth-child(2) {
  border-radius: 0;
  transform: rotate(45deg);
  background: var(--amber);
}
.culture-hero__shape i:nth-child(3) {
  border-radius: 100% 0 100% 100%;
  background: var(--accent-ink);
}
.culture-hero__showcase {
  margin-top: clamp(3rem, 5vw, 5rem);
  padding-bottom: 3rem;
}
.culture-hero__head {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: end;
  margin-bottom: 1.2rem;
}
.culture-hero__head h2 {
  font: 600 1.15rem var(--display);
  margin: 0;
}
.culture-hero__heading {
  min-width: 0;
}
.culture-hero__heading p {
  font-size: 0.8rem;
  color: var(--text-soft);
  margin: 0.5rem 0 0;
}
.culture-hero__controls {
  display: flex;
  gap: 0.4rem;
}
.culture-hero__controls button {
  min-width: 44px;
  min-height: 44px;
  border: 1px solid var(--line);
  border-radius: 50%;
  color: var(--text);
  background: var(--surface);
  font: inherit;
  cursor: pointer;
}
.culture-hero__controls button:disabled {
  opacity: 0.45;
  cursor: default;
}
.culture-hero__viewport {
  overflow-x: auto;
  overflow-y: hidden;
  padding: 0.5rem var(--gutter) 1rem;
  scroll-padding-inline: var(--gutter);
  scrollbar-width: thin;
  scrollbar-color: var(--text-soft) var(--canvas);
  overscroll-behavior-x: contain;
  cursor: grab;
}
.culture-hero__viewport[data-dragging='true'] {
  cursor: grabbing;
  user-select: none;
}
.culture-hero__rail {
  position: relative;
  display: flex;
  gap: 1.25rem;
  padding: 0;
  margin: 0;
  list-style: none;
  width: max-content;
  min-width: 100%;
}
.culture-hero__rail > li {
  position: relative;
  flex: 0 0 clamp(18rem, 29vw, 27rem);
  width: clamp(18rem, 29vw, 27rem);
  min-width: 0;
}
.culture-hero__agenda {
  display: flex;
  justify-content: flex-end;
  margin-top: 0.75rem;
  font-size: 0.85rem;
}
.culture-hero__rail :deep(.event-tile) {
  height: 100%;
}
.culture-hero__rail :deep(.event-tile__art) {
  height: 15rem;
}
.culture-hero__rail :deep(.event-tile__body > p) {
  display: none;
}
.culture-hero__state button {
  min-width: 44px;
  min-height: 44px;
  padding: 0.6rem 0.9rem;
  border: 1px solid var(--line);
  border-radius: 2rem;
  background: var(--surface);
  color: var(--text);
  font-size: 0.85rem;
}
.culture-hero__state {
  min-height: 15rem;
  display: grid;
  gap: 1rem;
  align-content: center;
  justify-items: center;
  text-align: center;
  color: var(--text-soft);
}
@media (max-width: 600px) {
  .culture-hero__intro h1 {
    font-size: clamp(2.4rem, 10.2vw, 3.7rem);
  }
  .culture-hero__actions {
    gap: 0.5rem 1rem;
  }
  .culture-hero__rail > li {
    flex-basis: 82vw;
    width: 82vw;
  }
}
</style>
