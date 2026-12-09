<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { language, t } from '../i18n'
import CulturalMap, { type MapCenter } from './CulturalMap.vue'
const props = defineProps<{ lat: number; lon: number; label: string; demo: boolean }>()
const origin = ref<MapCenter | null>(null)
const state = ref<'idle' | 'locating' | 'calculating' | 'ready' | 'error'>('idle')
const message = ref('')
const shownDistance = ref(0)
const actualDistance = ref<number | null>(null)
const numberLocale = computed(
  () => ({ es: 'es-MX', en: 'en-US', fr: 'fr-FR', pt: 'pt-BR' })[language.value],
)
const mapLabel = computed(() => t('Ubicación de {event}').replace('{event}', props.label))
const points = computed(() => [
  { id: 'event-location', lat: props.lat, lon: props.lon, label: props.label, demo: props.demo },
])
let alive = true
let frame = 0
let motion: MediaQueryList | null = null
function motionChange() {
  if (motion?.matches && actualDistance.value !== null) {
    cancelAnimationFrame(frame)
    shownDistance.value = actualDistance.value
    state.value = 'ready'
  }
}
function distanceBetween(a: MapCenter, b: MapCenter) {
  const radians = Math.PI / 180
  const halfLat = Math.sin(((b.lat - a.lat) * radians) / 2)
  const halfLon = Math.sin(((b.lon - a.lon) * radians) / 2)
  const value = halfLat ** 2 + Math.cos(a.lat * radians) * Math.cos(b.lat * radians) * halfLon ** 2
  return 6371.0088 * 2 * Math.atan2(Math.sqrt(value), Math.sqrt(Math.max(0, 1 - value)))
}
function locate() {
  if (!navigator.geolocation) {
    state.value = 'error'
    message.value = t(
      'Este navegador no ofrece ubicación. Puedes consultar la dirección y explorar el mapa.',
    )
    return
  }
  state.value = 'locating'
  message.value = t('Solicitando tu ubicación…')
  navigator.geolocation.getCurrentPosition(
    (position) => {
      if (!alive) return
      origin.value = { lat: position.coords.latitude, lon: position.coords.longitude }
      const distance = distanceBetween(origin.value, props)
      actualDistance.value = distance
      message.value = t(
        'Distancia calculada en este navegador. La ubicación no se guarda ni se asocia con tu cuenta.',
      )
      cancelAnimationFrame(frame)
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
        shownDistance.value = distance
        state.value = 'ready'
        return
      }
      state.value = 'calculating'
      const start = performance.now()
      function tick(now: number) {
        const t = Math.min(1, (now - start) / 900)
        shownDistance.value = distance * (1 - (1 - t) ** 3)
        if (t < 1) frame = requestAnimationFrame(tick)
        else state.value = 'ready'
      }
      frame = requestAnimationFrame(tick)
    },
    () => {
      if (alive) {
        state.value = 'error'
        message.value = t(
          'No pudimos acceder a tu ubicación. La dirección del evento sigue disponible.',
        )
      }
    },
    { timeout: 10000, maximumAge: 60000, enableHighAccuracy: false },
  )
}
onMounted(() => {
  motion = matchMedia('(prefers-reduced-motion: reduce)')
  motion.addEventListener('change', motionChange)
})
onUnmounted(() => {
  motion?.removeEventListener('change', motionChange)
  alive = false
  cancelAnimationFrame(frame)
})
</script>

<template>
  <div class="event-location">
    <div class="event-location__toolbar">
      <button
        type="button"
        :disabled="state === 'locating' || state === 'calculating'"
        @click="locate"
      >
        {{ state === 'locating' ? t('Localizando…') : t('Calcular distancia desde mi ubicación')
        }}<span aria-hidden="true">↗</span>
      </button>
      <p v-if="actualDistance !== null" class="event-location__distance">
        <span aria-hidden="true"
          >{{ shownDistance.toLocaleString(numberLocale, { maximumFractionDigits: 1 }) }} km</span
        ><span class="visually-hidden"
          >{{ actualDistance.toLocaleString(numberLocale, { maximumFractionDigits: 1 }) }}
          {{ t('kilómetros') }}</span
        ><small>{{ t('en línea recta · no es una ruta por calles') }}</small>
      </p>
    </div>
    <p v-if="message" class="event-location__message" role="status">{{ message }}</p>
    <div class="event-location__map">
      <CulturalMap
        :points="points"
        :center="origin || { lat, lon }"
        :show-origin="!!origin"
        :fit-points="true"
        :connect-origin="!!origin"
        :busy="state === 'calculating'"
        :zoom="13"
        :label="mapLabel"
        @error="message = t($event)"
      />
    </div>
    <p class="event-location__note">
      {{
        t(
          'El pin muestra las coordenadas publicadas del recinto. Confirma el acceso y los detalles en la fuente del evento.',
        )
      }}
    </p>
  </div>
</template>

<style scoped>
.event-location {
  color: var(--text);
}
.event-location__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  margin-block: 1.2rem;
}
.event-location__toolbar button {
  display: flex;
  align-items: center;
  gap: 1rem;
  min-height: 44px;
  padding: 0.7rem 1rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.8rem;
  color: var(--text);
  background: var(--surface);
  font: 650 0.85rem var(--body);
  text-align: left;
}
.event-location__distance {
  display: flex;
  flex-wrap: wrap;
  gap: 0.7rem;
  align-items: baseline;
  margin: 0;
  color: var(--accent-ink);
  font: 600 2rem var(--display);
  letter-spacing: -0.04em;
}
.event-location__distance small {
  font: 400 0.75rem var(--body);
  color: var(--text-soft);
  letter-spacing: 0;
}
.event-location__map {
  height: clamp(26rem, 50vw, 36rem);
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 1.6rem;
  overflow: hidden;
}
.event-location__message,
.event-location__note {
  color: var(--text-soft);
  font: 400 0.8rem/1.5 var(--body);
}
.visually-hidden {
  position: absolute !important;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
