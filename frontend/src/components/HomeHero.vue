<script setup lang="ts">
import { t } from '../i18n'
import { computed, onMounted, onUnmounted, ref, watch, nextTick } from 'vue'
import type { CulturalEvent } from '../api/radar'
import EventTile from './EventTile.vue'
import RequestLoader from './RequestLoader.vue'
const props = defineProps<{ events: CulturalEvent[]; state: 'loading' | 'ready' | 'error' }>()
defineEmits<{ retry: [] }>()
const viewport = ref<HTMLElement | null>(null),
  track = ref<HTMLElement | null>(null),
  group = ref<HTMLElement | null>(null)
const copies = ref(1),
  focused = ref(false)
const media = matchMedia('(prefers-reduced-motion: reduce)'),
  reduced = ref(media.matches || document.documentElement.hasAttribute('data-reduce-motion'))
const cards = computed(() => props.events.slice(0, 8))
let width = 0,
  offset = 0,
  frame = 0,
  previous = 0,
  visible = false
let resize: ResizeObserver | undefined, observer: IntersectionObserver | undefined
function measure() {
  width = group.value?.getBoundingClientRect().width || 0
  copies.value = width ? Math.max(1, Math.ceil((viewport.value?.clientWidth || 0) / width)) : 1
  if (width) offset %= width
}
function draw(now: number) {
  if (!visible || reduced.value || document.hidden || focused.value) {
    frame = 0
    previous = 0
    return
  }
  if (width && track.value) {
    offset = (offset + Math.min(40, previous ? now - previous : 0) * 0.027) % width
    track.value.style.transform = `translate3d(${-offset}px,0,0)`
  }
  previous = now
  frame = requestAnimationFrame(draw)
}
function resume() {
  if (!frame && !reduced.value && visible && !document.hidden && !focused.value)
    frame = requestAnimationFrame(draw)
}
function motionChange() {
  reduced.value = media.matches || document.documentElement.hasAttribute('data-reduce-motion')
  cancelAnimationFrame(frame)
  frame = 0
  previous = 0
  offset = 0
  if (track.value) track.value.style.transform = ''
  resume()
}
function focusin(event: FocusEvent) {
  const link = (event.target as HTMLElement).closest('a')
  if (!link?.matches(':focus-visible') || link.closest('[data-clone]')) return
  focused.value = true
  const item = link.closest('li') as HTMLElement | null
  if (item && track.value) {
    offset = item.offsetLeft
    track.value.style.transform = reduced.value ? '' : `translate3d(${-offset}px,0,0)`
  }
}
function focusout(event: FocusEvent) {
  if (!viewport.value?.contains(event.relatedTarget as Node)) {
    focused.value = false
    resume()
  }
}
function visibility() {
  if (document.hidden) {
    cancelAnimationFrame(frame)
    frame = 0
    previous = 0
  } else resume()
}
watch(
  [cards, group],
  async () => {
    await nextTick()
    resize?.disconnect()
    if (group.value) resize?.observe(group.value)
    measure()
    resume()
  },
  { flush: 'post' },
)
onMounted(() => {
  resize = new ResizeObserver(measure)
  if (group.value) resize.observe(group.value)
  observer = new IntersectionObserver(([entry]) => {
    visible = !!entry?.isIntersecting
    resume()
  })
  if (viewport.value) observer.observe(viewport.value)
  media.addEventListener('change', motionChange)
  window.addEventListener('radar-accessibility-change', motionChange)
  document.addEventListener('visibilitychange', visibility)
  measure()
})
onUnmounted(() => {
  cancelAnimationFrame(frame)
  resize?.disconnect()
  observer?.disconnect()
  media.removeEventListener('change', motionChange)
  window.removeEventListener('radar-accessibility-change', motionChange)
  document.removeEventListener('visibilitychange', visibility)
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
        <h2>{{ t('En el radar') }}</h2>
        <span>{{ t('Eventos del catálogo público') }}</span>
      </div>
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
        ref="viewport"
        class="culture-hero__viewport"
        :hidden="state !== 'ready' || !cards.length"
        :data-reduced="reduced"
        @focusin="focusin"
        @focusout="focusout"
      >
        <div v-if="cards.length" ref="track" class="culture-hero__track">
          <ul
            ref="group"
            class="culture-hero__rail"
            role="list"
            :aria-label="t('Eventos públicos para descubrir')"
          >
            <li v-for="(event, index) in cards" :key="event.id">
              <EventTile :event="event" :priority="index === 0" />
            </li>
          </ul>
          <template v-if="!reduced">
            <ul
              v-for="copy in copies"
              :key="copy"
              class="culture-hero__rail culture-hero__clone"
              aria-hidden="true"
              data-clone
            >
              <li v-for="event in cards" :key="event.id">
                <div inert><EventTile :event="event" /></div>
                <a
                  class="culture-hero__clone-link"
                  tabindex="-1"
                  :href="`/eventos/${encodeURIComponent(event.slug)}/`"
                  :aria-label="event.title"
                ></a>
              </li>
            </ul>
          </template>
        </div>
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
  align-items: center;
  margin-bottom: 1.2rem;
}
.culture-hero__head h2 {
  font: 600 1.15rem var(--display);
  margin: 0;
}
.culture-hero__head > span {
  font-size: 0.8rem;
  color: var(--text-soft);
}
.culture-hero__viewport {
  overflow: clip;
  padding: 0.5rem var(--gutter) 1rem;
}
.culture-hero__track {
  display: flex;
  width: max-content;
  will-change: transform;
}
.culture-hero__rail {
  position: relative;
  display: flex;
  gap: 1.25rem;
  padding: 0 1.25rem 0 0;
  margin: 0;
  list-style: none;
  flex: none;
}
.culture-hero__rail > li {
  position: relative;
  flex: 0 0 clamp(18rem, 29vw, 27rem);
  width: clamp(18rem, 29vw, 27rem);
  min-width: 0;
}
.culture-hero__clone li > div {
  height: 100%;
}
.culture-hero__clone-link {
  position: absolute;
  inset: 0;
  border-radius: 1.6rem;
}
.culture-hero__agenda {
  display: flex;
  justify-content: flex-end;
  margin-top: 0.75rem;
  font-size: 0.85rem;
}
[data-reduced='true'].culture-hero__viewport {
  overflow-x: auto;
}
[data-reduced='true'] .culture-hero__track {
  transform: none !important;
  will-change: auto;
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

  .culture-hero__head > span {
    max-width: 9rem;
    text-align: right;
  }
}
</style>
