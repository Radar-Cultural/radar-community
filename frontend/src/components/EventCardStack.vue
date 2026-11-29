<!--
Orbit Card Stack port for Radar Cultural.
Copyright (c) 2026 Harsh Jadhav. Licensed under the MIT License.
Original source: https://github.com/harshjdhv/componentry (commit 0fd9e13).
License notice: frontend/THIRD_PARTY_NOTICES.md.
-->
<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { formatEventTeaserDate } from '../api/formatDate'
import type { CulturalEvent } from '../api/radar'
import CulturalShape from './CulturalShape.vue'

const props = defineProps<{ events: CulturalEvent[] }>()
const cards = computed(() => props.events.slice(0, 5))
const active = ref(0)
const opened = ref(false)
const reduced = ref(false)
const stage = ref<HTMLElement | null>(null)
const stageWidth = ref(0)
const cardWidth = ref(336)
const cardHeight = ref(310)
const compact = ref(false)
const announcement = ref('')
let resizeObserver: ResizeObserver | undefined
let motionQuery: MediaQueryList | undefined
let hoverQuery: MediaQueryList | undefined
let lastPointerType = ''
let lastTouchAt = 0

const spread = computed(() => {
  if (cards.value.length < 2) return 0
  return Math.min(
    168,
    Math.max(24, (stageWidth.value - cardWidth.value) / (cards.value.length - 1)),
  )
})

function measure() {
  if (!stage.value) return
  stageWidth.value = Math.max(0, stage.value.clientWidth - 176)
  cardWidth.value = stage.value.querySelector<HTMLElement>('.event-stack__card')?.offsetWidth ?? 336
  cardHeight.value =
    stage.value.querySelector<HTMLElement>('.event-stack__card')?.offsetHeight ?? 310
  compact.value = window.innerWidth <= 600
}

const fanShift = computed(() => {
  if (!compact.value || !opened.value || reduced.value) return 0
  const orbit = active.value - (cards.value.length - 1) / 2
  const rotatedCenter = Math.sin((orbit * 8.5 * Math.PI) / 180) * (cardHeight.value / 2)
  return -orbit * spread.value - rotatedCenter
})

function cardStyle(index: number) {
  const orbit = index - (cards.value.length - 1) / 2
  const stack = index
  const x = opened.value ? orbit * spread.value : stack * 10
  const y = opened.value
    ? Math.abs(orbit) * 30 + Math.max(0, Math.abs(orbit) - 1) * 10
    : Math.abs(stack) * 5
  const lift = opened.value && index === active.value ? 34 : 0
  const rotation = opened.value ? orbit * 8.5 : stack * 2.8
  return {
    zIndex: index === active.value ? 80 : 50 - Math.abs(index - active.value),
    transform: `translate(calc(-50% + ${x}px), calc(-50% + ${y - lift}px)) rotate(${rotation}deg) scale(${opened.value ? 0.985 : 0.97})`,
  }
}

function select(index: number, announce = false) {
  if (!cards.value.length) return
  active.value = (index + cards.value.length) % cards.value.length
  opened.value = true
  if (announce) {
    announcement.value = `Evento ${active.value + 1} de ${cards.value.length}: ${cards.value[active.value]?.title}`
  }
}

function close() {
  opened.value = false
  active.value = 0
  announcement.value = ''
}

function move(direction: -1 | 1, focusCard = false) {
  if (cards.value.length < 2) return
  select(active.value + direction, true)
  if (focusCard) {
    void nextTick(() => {
      const links = stage.value?.querySelectorAll<HTMLAnchorElement>('.event-stack__surface')
      links?.[active.value]?.focus({ preventScroll: true })
    })
  }
}

function onKeydown(event: KeyboardEvent) {
  lastPointerType = 'keyboard'
  if (reduced.value) return
  const direction =
    event.key === 'ArrowRight' || event.key === 'ArrowDown'
      ? 1
      : event.key === 'ArrowLeft' || event.key === 'ArrowUp'
        ? -1
        : 0
  if (direction && event.target instanceof HTMLAnchorElement) {
    event.preventDefault()
    move(direction, true)
  } else if (event.key === 'Escape') {
    event.preventDefault()
    close()
  }
}

function onPointerEnter(event: PointerEvent, index: number) {
  if (event.pointerType === 'mouse' && !reduced.value) select(index)
}

function onPointerDown(event: PointerEvent) {
  lastPointerType = event.pointerType
  if (event.pointerType === 'touch' || event.pointerType === 'pen') lastTouchAt = Date.now()
}

function onFocus(index: number) {
  if (!reduced.value && Date.now() - lastTouchAt > 500) select(index)
}

function onClick(event: MouseEvent, index: number) {
  if (reduced.value || event.detail === 0) return
  if (index !== active.value && (lastPointerType !== 'mouse' || hoverQuery?.matches)) {
    event.preventDefault()
    select(index)
  }
}

function onPointerLeave(event: PointerEvent) {
  if (event.pointerType === 'mouse' && !stage.value?.contains(document.activeElement)) close()
}

function onFocusOut(event: FocusEvent) {
  if (!stage.value?.contains(event.relatedTarget as Node | null)) close()
}

function onMotionChange(event: MediaQueryListEvent) {
  reduced.value = event.matches
  if (event.matches) close()
}

function formatLocalDateTime(event: CulturalEvent) {
  const date = formatEventTeaserDate(event.starts_at, null)
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
  const options: Intl.DateTimeFormatOptions = {
    hour: 'numeric',
    minute: '2-digit',
    timeZone: zone,
    timeZoneName: 'short',
  }
  try {
    return `${date} · ${new Intl.DateTimeFormat('es-MX', options).format(new Date(event.starts_at))}`
  } catch (error) {
    if (!(error instanceof RangeError)) throw error
    return `${date} · ${new Intl.DateTimeFormat('es-MX', { ...options, timeZone: 'UTC' }).format(new Date(event.starts_at))}`
  }
}

function attendanceLabel(mode: CulturalEvent['attendance_mode']) {
  if (mode === 'OnlineEventAttendanceMode') return 'En línea'
  if (mode === 'MixedEventAttendanceMode') return 'Híbrida'
  return 'Presencial'
}

function shapeFor(event: CulturalEvent): 'book' | 'music' | 'stage' | 'cinema' | 'visual' | null {
  const names = event.categories
    .map((category) => `${category.name} ${category.slug}`)
    .join(' ')
    .toLowerCase()
  if (/libro|lectura|literatura|editorial/.test(names)) return 'book'
  if (/m[uú]sica|concierto|sonoro/.test(names)) return 'music'
  if (/danza|teatro|escena|perform/.test(names)) return 'stage'
  if (/cine|pel[ií]cula|audiovisual/.test(names)) return 'cinema'
  if (/arte|visual|pintura|fotograf[ií]a|exposici[oó]n/.test(names)) return 'visual'
  return null
}

watch(cards, () => {
  close()
  void nextTick(measure)
})

onMounted(() => {
  motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  hoverQuery = window.matchMedia('(hover: none)')
  reduced.value = motionQuery.matches
  motionQuery.addEventListener('change', onMotionChange)
  resizeObserver = new ResizeObserver(measure)
  if (stage.value) resizeObserver.observe(stage.value)
  void nextTick(measure)
})

onUnmounted(() => {
  motionQuery?.removeEventListener('change', onMotionChange)
  resizeObserver?.disconnect()
})
</script>

<template>
  <section class="event-stack" aria-label="Explora eventos de esta página">
    <div
      ref="stage"
      class="event-stack__stage"
      :class="{ 'event-stack__stage--reduced': reduced }"
      @keydown="onKeydown"
      @pointerleave="onPointerLeave"
      @focusout="onFocusOut"
    >
      <ul
        class="event-stack__cards"
        role="list"
        :style="!reduced && compact ? { transform: `translateX(${fanShift}px)` } : undefined"
      >
        <li
          v-for="(event, index) in cards"
          :key="event.id"
          class="event-stack__card"
          :style="reduced ? undefined : cardStyle(index)"
        >
          <a
            class="event-stack__surface"
            :href="`/eventos/${encodeURIComponent(event.slug)}/`"
            :aria-current="!reduced && index === active ? 'true' : undefined"
            @pointerenter="onPointerEnter($event, index)"
            @pointerdown="onPointerDown"
            @focus="onFocus(index)"
            @click="onClick($event, index)"
          >
            <span class="event-stack__visual">
              <img
                v-if="event.image"
                decoding="async"
                fetchpriority="low"
                :src="event.image.url"
                alt=""
                loading="lazy"
              />
              <CulturalShape v-else-if="shapeFor(event)" :kind="shapeFor(event)!" />
              <svg v-else viewBox="0 0 180 180" aria-hidden="true" focusable="false">
                <circle cx="90" cy="90" r="56" fill="none" stroke="var(--wine)" stroke-width="12" />
                <circle cx="90" cy="90" r="14" fill="var(--coral)" />
                <path
                  d="M90 12V34M90 146v22M12 90h22M146 90h22"
                  stroke="var(--amber)"
                  stroke-width="7"
                  stroke-linecap="round"
                />
              </svg>
              <span class="event-stack__arrow" aria-hidden="true">
                <svg viewBox="0 0 24 24" focusable="false">
                  <circle cx="12" cy="12" r="10" fill="currentColor" />
                  <path
                    d="M8 16L16 8M10 8h6v6"
                    fill="none"
                    stroke="var(--canvas)"
                    stroke-width="1.8"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  />
                </svg>
              </span>
            </span>
            <span class="event-stack__copy">
              <span class="event-stack__category">{{
                event.categories[0]?.name || 'Evento cultural'
              }}</span>
              <strong :lang="event.language_code || undefined">{{ event.title }}</strong>
              <time :datetime="event.starts_at">{{ formatLocalDateTime(event) }}</time>
              <span class="event-stack__details">
                <span>{{ attendanceLabel(event.attendance_mode) }}</span>
                <span v-if="event.place?.name">{{ event.place.name }}</span>
              </span>
              <span class="event-stack__footer">{{
                event.title.startsWith('DEMO ·') ? 'DEMO' : 'Ver evento'
              }}</span>
            </span>
          </a>
        </li>
      </ul>
    </div>
    <div v-if="!reduced && cards.length > 1" class="event-stack__controls">
      <button type="button" aria-label="Evento anterior" @click="move(-1)">
        <span aria-hidden="true">←</span>
      </button>
      <span class="event-stack__count">{{ active + 1 }} de {{ cards.length }}</span>
      <button type="button" aria-label="Evento siguiente" @click="move(1)">
        <span aria-hidden="true">→</span>
      </button>
    </div>
    <p class="visually-hidden" aria-live="polite">{{ announcement }}</p>
  </section>
</template>

<style scoped>
.event-stack {
  margin-bottom: clamp(3.5rem, 6vw, 6rem);
}
.event-stack__stage {
  position: relative;
  width: min(100%, 61.25rem);
  height: 31.25rem;
  margin-inline: auto;
  padding-inline: 5.5rem;
  overflow: hidden;
}
.event-stack__cards {
  position: absolute;
  inset: 0;
  margin: 0;
  padding: 0;
  list-style: none;
  transition: transform 360ms cubic-bezier(0.22, 1, 0.36, 1);
}
.event-stack__card {
  position: absolute;
  top: 50%;
  left: 50%;
  width: min(78vw, 21rem);
  height: 19.375rem;
  transform-origin: center bottom;
  transition: transform 360ms cubic-bezier(0.22, 1, 0.36, 1);
}
.event-stack__surface {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  padding: 0.875rem;
  overflow: hidden;
  border: 1px solid var(--line-strong);
  border-radius: 1.75rem;
  background: var(--surface);
  box-shadow: var(--shadow);
  color: var(--text);
  text-decoration: none;
}
.event-stack__surface:focus-visible {
  outline: 3px solid var(--focus-ring);
  outline-offset: -4px;
}
.event-stack__visual {
  position: relative;
  display: block;
  height: 7rem;
  overflow: hidden;
  border-radius: 1.2rem;
  background: var(--canvas);
}
.event-stack__visual > img,
.event-stack__visual > .cultural-shape,
.event-stack__visual > svg {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.event-stack__arrow {
  position: absolute;
  top: 0.5rem;
  right: 0.5rem;
  width: 2.75rem;
  height: 2.75rem;
  color: var(--text);
}
.event-stack__arrow svg {
  width: 100%;
  height: 100%;
}
.event-stack__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 0.25rem;
  min-height: 0;
  padding: 0.5rem 0.35rem 0.25rem;
}
.event-stack__category,
.event-stack__footer {
  color: var(--accent-ink);
  font-size: 0.78rem;
  font-weight: 700;
}
.event-stack__category {
  text-transform: uppercase;
  letter-spacing: 0.08em;
}
.event-stack__copy strong {
  display: -webkit-box;
  overflow: hidden;
  font: 700 1.25rem/1.17 var(--display);
  letter-spacing: -0.035em;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
.event-stack__copy time,
.event-stack__details {
  color: var(--text-soft);
  font-size: 0.86rem;
  line-height: 1.35;
}
.event-stack__details {
  display: flex;
  flex-wrap: wrap;
  gap: 0.2rem 0.65rem;
}
.event-stack__footer {
  margin-top: auto;
  padding-top: 0.4rem;
  border-top: 1px solid var(--line);
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
.event-stack__controls {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 1rem;
  margin-top: 0.75rem;
}
.event-stack__controls button {
  display: grid;
  place-items: center;
  width: 2.75rem;
  height: 2.75rem;
  border: 1px solid var(--line-strong);
  border-radius: 50%;
  background: var(--surface);
  color: var(--text);
  font-size: 1.2rem;
  cursor: pointer;
}
.event-stack__controls button:focus-visible {
  outline: 3px solid var(--focus-ring);
  outline-offset: 2px;
}
.event-stack__count {
  min-width: 4.6rem;
  color: var(--text);
  font-size: 0.9rem;
  font-weight: 700;
  text-align: center;
}
@media (max-width: 600px) {
  .event-stack__stage {
    width: 100vw;
    margin-left: calc(50% - 50vw);
  }
}
@media (prefers-reduced-motion: reduce) {
  .event-stack__stage {
    width: min(100%, 61.25rem);
    height: auto;
    margin-inline: auto;
    padding-inline: 0;
    overflow: visible;
  }
  .event-stack__cards {
    position: static;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr));
    gap: 1rem;
    transition: none;
  }
  .event-stack__card {
    position: static;
    width: 100%;
    height: auto;
    min-height: 19.375rem;
    transform: none !important;
    transition: none;
  }
  .event-stack__copy strong {
    display: block;
    overflow: visible;
  }
}
</style>
