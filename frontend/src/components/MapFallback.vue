<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { t } from '../i18n'
import type { MapPoint, MapCenter } from './CulturalMap.vue'
import {
  fittedView,
  nearLongitude,
  project,
  radiusRing,
  screenGroups,
  unproject,
} from '../map/geometry'
import MapRadius from './MapRadius.vue'
const props = defineProps<{
  points: MapPoint[]
  center: MapCenter | null
  radiusKm: number
  zoom: number
  fitPoints: boolean
  showOrigin: boolean
  connectOrigin: boolean
  picking: boolean
  busy: boolean
  selectedId: string
  interactiveMarkers: boolean
}>()
const emit = defineEmits<{
  select: [id: string]
  pick: [point: MapCenter]
  group: [points: MapPoint[]]
}>()
const root = ref<HTMLElement | null>(null),
  width = ref(600),
  height = ref(480),
  zoom = ref(props.center ? props.zoom : 2),
  view = ref<MapCenter>(props.center || { lat: 22, lon: 0 }),
  tileFailed = ref(false)
let observer: ResizeObserver | null = null
let movingOrigin = false
const originPreview = ref<MapCenter | null>(null)
let drag: {
  id: number
  touch: boolean
  x: number
  y: number
  center: { x: number; y: number }
  moved: boolean
} | null = null
const origin = computed(() => project(view.value, zoom.value))
function screen(p: MapCenter) {
  const projected = project({ ...p, lon: nearLongitude(p.lon, view.value.lon) }, zoom.value)
  return {
    x: projected.x - origin.value.x + width.value / 2,
    y: projected.y - origin.value.y + height.value / 2,
  }
}
const ring = computed(() =>
  (originPreview.value || props.center) && props.radiusKm
    ? radiusRing((originPreview.value || props.center)!, props.radiusKm).map(screen)
    : [],
)
const centerScreen = computed(() => {
  const point = originPreview.value || props.center
  return point ? screen(point) : { x: 0, y: 0 }
})
const connection = computed(() =>
  props.connectOrigin && props.center && props.points[0]
    ? [screen(props.center), screen(props.points[0])]
    : [],
)
const groups = computed(() =>
  screenGroups(props.points.map((p) => ({ ...p, ...screen(p) })))
    .map((members) => ({
      key: members
        .map((p) => p.id)
        .sort()
        .join(','),
      members,
      x: members.reduce((s, p) => s + p.x, 0) / members.length,
      y: members.reduce((s, p) => s + p.y, 0) / members.length,
    }))
    .filter((p) => p.x >= -30 && p.x <= width.value + 30 && p.y >= -30 && p.y <= height.value + 30),
)
const tiles = computed(() => {
  const left = origin.value.x - width.value / 2,
    top = origin.value.y - height.value / 2,
    count = 2 ** zoom.value,
    result = []
  for (let x = Math.floor(left / 256); x <= Math.floor((left + width.value) / 256); x++)
    for (let y = Math.floor(top / 256); y <= Math.floor((top + height.value) / 256); y++)
      if (y >= 0 && y < count) {
        const wrapped = ((x % count) + count) % count
        result.push({
          key: `${zoom.value}/${x}/${y}`,
          x: x * 256 - left,
          y: y * 256 - top,
          url: (
            import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
          )
            .replace('{z}', String(zoom.value))
            .replace('{x}', String(wrapped))
            .replace('{y}', String(y)),
        })
      }
  return result
})
function fit() {
  const target =
    props.center && props.radiusKm
      ? radiusRing(props.center, props.radiusKm)
      : props.fitPoints && props.points.length
        ? [...props.points, ...(props.center ? [props.center] : [])]
        : null
  if (target) {
    const fitted = fittedView(target, width.value, height.value)
    zoom.value = fitted.zoom
    view.value = fitted.center
  } else if (props.center) {
    view.value = props.center
    zoom.value = props.zoom
  } else {
    view.value = { lat: 22, lon: 0 }
    zoom.value = 2
  }
}
function zoomBy(delta: number) {
  zoom.value = Math.max(0, Math.min(18, zoom.value + delta))
}
function pan(x: number, y: number) {
  const p = origin.value
  view.value = unproject(p.x + x, p.y + y, zoom.value)
}
function key(event: KeyboardEvent) {
  if (event.target !== event.currentTarget) return
  const direction: { [key: string]: [number, number] } = {
    ArrowLeft: [-100, 0],
    ArrowRight: [100, 0],
    ArrowUp: [0, -100],
    ArrowDown: [0, 100],
  }
  const delta = direction[event.key]
  if (delta) {
    event.preventDefault()
    pan(delta[0], delta[1])
  } else if (['+', '=', '-'].includes(event.key)) {
    event.preventDefault()
    zoomBy(event.key === '-' ? -1 : 1)
  }
}
function cancelDrag() {
  drag = null
  movingOrigin = false
  originPreview.value = null
}
function wheel(event: WheelEvent) {
  if (!event.ctrlKey) return
  event.preventDefault()
  zoomBy(event.deltaY < 0 ? 1 : -1)
}
function originDown(event: PointerEvent) {
  if (!props.interactiveMarkers) return
  if (!event.isPrimary || event.button !== 0) return
  event.stopPropagation()
  event.preventDefault()
  movingOrigin = true
  root.value?.setPointerCapture(event.pointerId)
}
function pointAt(event: PointerEvent): MapCenter {
  const r = root.value!.getBoundingClientRect()
  return unproject(
    origin.value.x + event.clientX - r.left - width.value / 2,
    origin.value.y + event.clientY - r.top - height.value / 2,
    zoom.value,
  )
}
function down(event: PointerEvent) {
  if ((event.target as HTMLElement).closest('button,a')) return
  if (!event.isPrimary || event.button !== 0) return
  drag = {
    id: event.pointerId,
    touch: event.pointerType === 'touch',
    x: event.clientX,
    y: event.clientY,
    center: origin.value,
    moved: false,
  }
  if (!drag.touch) root.value?.setPointerCapture(event.pointerId)
}
function move(event: PointerEvent) {
  if (movingOrigin) {
    originPreview.value = pointAt(event)
    return
  }
  if (!drag || drag.id !== event.pointerId) return
  const dx = event.clientX - drag.x,
    dy = event.clientY - drag.y
  if (!drag.moved && drag.touch && Math.abs(dy) > Math.max(5, Math.abs(dx))) {
    drag = null
    return
  }
  drag.moved ||= Math.hypot(dx, dy) > 5
  if (drag.moved) {
    root.value?.setPointerCapture(event.pointerId)
    view.value = unproject(drag.center.x - dx, drag.center.y - (drag.touch ? 0 : dy), zoom.value)
  }
}
function up(event: PointerEvent) {
  if (!event.isPrimary || event.button !== 0) return
  if (movingOrigin) {
    movingOrigin = false
    originPreview.value = null
    emit('pick', pointAt(event))
    return
  }
  if ((event.target as HTMLElement).closest('button,a')) return
  if (!drag || drag.id !== event.pointerId) return
  const moved = drag.moved
  drag = null
  if (props.picking && !moved) {
    const r = root.value!.getBoundingClientRect()
    emit(
      'pick',
      unproject(
        origin.value.x + event.clientX - r.left - width.value / 2,
        origin.value.y + event.clientY - r.top - height.value / 2,
        zoom.value,
      ),
    )
  }
}
function activate(members: MapPoint[]) {
  if (!props.interactiveMarkers) return
  if (members.length === 1) emit('select', members[0]!.id)
  else emit('group', members)
}
watch(() => [props.center, props.radiusKm, props.fitPoints], fit, { deep: true })
watch(() => props.interactiveMarkers, cancelDrag)
watch(
  () => props.points,
  () => {
    if (props.fitPoints && !props.center) fit()
  },
)
onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    if (entry) {
      width.value = entry.contentRect.width
      height.value = entry.contentRect.height
      fit()
    }
  })
  observer.observe(root.value!)
  fit()
})
onUnmounted(() => observer?.disconnect())
defineExpose({
  zoomBy,
  pan,
  visibleCenter: () => view.value,
  focus: () => root.value?.focus({ preventScroll: true }),
})
</script>
<template>
  <div
    ref="root"
    class="cultural-map__fallback"
    tabindex="0"
    role="region"
    :aria-label="t('Mapa 2D. Flechas para mover; más y menos o Ctrl y rueda para ampliar.')"
    @keydown="key"
    @pointerdown="down"
    @pointermove="move"
    @pointerup="up"
    @pointercancel="cancelDrag"
    @wheel="wheel"
  >
    <div class="cultural-map__tiles" aria-hidden="true">
      <img
        v-for="tile in tiles"
        :key="tile.key"
        decoding="async"
        fetchpriority="auto"
        :src="tile.url"
        alt=""
        draggable="false"
        :style="{ left: `${tile.x}px`, top: `${tile.y}px` }"
        @error="tileFailed = true"
      />
    </div>
    <MapRadius :ring="ring" :origin="centerScreen" :busy="busy" /><svg
      v-if="connection.length"
      class="cultural-map__radius"
      aria-hidden="true"
    >
      <line
        :x1="connection[0]!.x"
        :y1="connection[0]!.y"
        :x2="connection[1]!.x"
        :y2="connection[1]!.y"
        stroke="var(--accent-ink)"
        stroke-width="3"
        stroke-dasharray="6 6"
      /></svg
    ><component
      :is="interactiveMarkers ? 'button' : 'span'"
      v-if="center && showOrigin"
      class="cultural-map__fallback-origin"
      :class="{ 'cultural-map__marker--static': !interactiveMarkers }"
      :style="{ left: `${centerScreen.x}px`, top: `${centerScreen.y}px` }"
      :type="interactiveMarkers ? 'button' : undefined"
      :role="interactiveMarkers ? undefined : 'img'"
      :aria-label="
        t(
          interactiveMarkers
            ? 'Punto de búsqueda. Arrastra para cambiarlo; usa las coordenadas como alternativa.'
            : 'Tu ubicación',
        )
      "
      v-on="interactiveMarkers ? { pointerdown: originDown } : {}"
    /><component
      :is="interactiveMarkers ? 'button' : 'span'"
      v-for="group in groups"
      :key="group.key"
      :type="interactiveMarkers ? 'button' : undefined"
      :role="interactiveMarkers ? undefined : 'img'"
      class="cultural-map__pin"
      :class="{
        'cultural-map__cluster': group.members.length > 1,
        'cultural-map__marker--static': !interactiveMarkers,
      }"
      :style="{ left: `${group.x}px`, top: `${group.y}px` }"
      :aria-label="
        group.members.length > 1
          ? `${t(interactiveMarkers ? 'Ver grupo de eventos' : 'Eventos de esta zona')}: ${group.members.length}`
          : group.members[0]!.label
      "
      :aria-pressed="
        interactiveMarkers ? group.members.some((p) => p.id === selectedId) : undefined
      "
      v-on="interactiveMarkers ? { click: () => activate(group.members) } : {}"
    >
      <span v-if="group.members.length > 1">{{ group.members.length }}</span
      ><span v-else class="cultural-map__pin-shape"
        ><span>{{ group.members[0]!.demo ? 'D' : '•' }}</span></span
      >
    </component>
    <p v-if="tileFailed" class="cultural-map__tile-warning" role="status">
      {{ t('No cargó parte del fondo; los puntos y la lista siguen disponibles.') }}
    </p>
    <a
      class="cultural-map__attribution"
      href="https://www.openstreetmap.org/copyright"
      target="_blank"
      rel="noopener noreferrer"
      >© OpenStreetMap contributors</a
    >
  </div>
</template>
