<script setup lang="ts">
import { computed, useId } from 'vue'
const props = defineProps<{
  ring: Array<{ x: number; y: number }>
  origin: { x: number; y: number }
  busy: boolean
}>()
const id = useId()
const path = computed(
  () => props.ring.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' ') + ' Z',
)
</script>
<template>
  <svg v-if="ring.length" class="cultural-map__radius" aria-hidden="true">
    <defs>
      <clipPath :id="id"><path :d="path" /></clipPath>
    </defs>
    <path :d="path" class="cultural-map__radius-area" />
    <g v-if="busy" :clip-path="`url(#${id})`">
      <path
        class="cultural-map__sweep"
        :style="{ transformOrigin: `${origin.x}px ${origin.y}px` }"
        :d="`M${origin.x},${origin.y} l2000,-800 v1600 Z`"
      />
    </g>
  </svg>
</template>
