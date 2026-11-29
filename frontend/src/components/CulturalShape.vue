<script setup lang="ts">
defineProps<{ kind: 'book' | 'music' | 'stage' | 'cinema' | 'visual' }>()
</script>

<template>
  <svg class="cultural-shape" viewBox="0 0 180 180" aria-hidden="true" focusable="false">
    <g v-if="kind === 'book'">
      <rect width="180" height="180" fill="var(--coral)" />
      <path d="M18 45 Q51 28 88 46 V145 Q52 127 18 145 Z" fill="var(--light-text)" />
      <path d="M92 46 Q129 28 162 45 V145 Q128 127 92 145 Z" fill="var(--light-text)" />
      <path
        d="M90 47 V149 M31 65 Q54 55 75 66 M105 66 Q126 55 149 65 M31 84 Q54 75 75 85 M105 85 Q126 75 149 84"
        fill="none"
        stroke="var(--wine)"
        stroke-linecap="round"
        stroke-width="3"
      />
      <circle cx="91" cy="27" r="7" fill="var(--amber)" />
    </g>
    <g v-else-if="kind === 'music'">
      <path d="M0 90 A90 90 0 0 1 180 90 V180 H0 Z" fill="var(--amber)" />
      <circle cx="91" cy="112" r="57" fill="var(--wine)" />
      <circle cx="91" cy="112" r="38" fill="none" stroke="var(--coral)" stroke-width="5" />
      <circle cx="91" cy="112" r="12" fill="var(--light-text)" />
      <path
        d="M138 18 V69 Q132 62 120 65"
        fill="none"
        stroke="var(--wine)"
        stroke-linecap="round"
        stroke-width="7"
      />
      <circle cx="120" cy="70" r="8" fill="var(--wine)" />
    </g>
    <g v-else-if="kind === 'stage'">
      <path d="M12 166 V91 A78 78 0 0 1 168 91 V166 Z" fill="var(--wine)" />
      <path d="M38 163 V91 A52 52 0 0 1 142 91 V163 Z" fill="var(--coral)" />
      <circle cx="90" cy="88" r="23" fill="var(--amber)" />
      <rect x="20" y="156" width="140" height="10" fill="var(--light-text)" />
      <path d="M45 94 V149 M135 94 V149" stroke="var(--wine)" stroke-width="4" />
    </g>
    <g v-else-if="kind === 'cinema'">
      <rect x="8" y="28" width="164" height="124" fill="var(--wine)" />
      <rect x="24" y="45" width="132" height="90" fill="var(--light-text)" />
      <circle cx="90" cy="90" r="31" fill="var(--coral)" />
      <path d="M77 73 L113 90 L77 107 Z" fill="var(--ink)" />
      <path
        d="M20 15 H160 M20 165 H160"
        stroke="var(--amber)"
        stroke-linecap="round"
        stroke-width="8"
      />
      <path
        d="M36 19 V28 M67 19 V28 M113 19 V28 M144 19 V28 M36 152 V161 M67 152 V161 M113 152 V161 M144 152 V161"
        stroke="var(--wine)"
        stroke-width="5"
      />
    </g>
    <g v-else>
      <path d="M10 90 A80 80 0 0 1 90 10 V90 Z" fill="var(--coral)" />
      <path d="M90 10 A80 80 0 0 1 170 90 H90 Z" fill="var(--wine)" />
      <path d="M10 90 H90 V170 A80 80 0 0 1 10 90" fill="var(--amber)" />
      <circle cx="130" cy="130" r="30" fill="var(--coral)" />
      <path d="M93 96 H165 M93 107 H165 M93 118 H165" stroke="var(--wine)" stroke-width="3" />
    </g>
  </svg>
</template>

<style scoped>
.cultural-shape {
  display: block;
  width: 100%;
  height: 100%;
}
</style>
