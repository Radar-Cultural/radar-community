<script setup lang="ts">
defineProps<{ kind: 'curious' | 'artist' | 'space' | 'collective' | 'publisher' | 'developer' }>()
</script>
<template>
  <svg viewBox="0 0 100 100" fill="none" aria-hidden="true" focusable="false">
    <g v-if="kind === 'curious'">
      <circle cx="50" cy="50" r="42" fill="var(--coral)" />
      <circle cx="50" cy="50" r="30" stroke="var(--ink)" stroke-width="3" />
      <path d="m65 32-8 27-24 12 9-27Z" fill="var(--light-text)" />
      <path d="m65 32-16 20-7-8Z" fill="var(--wine)" />
    </g>
    <g v-else-if="kind === 'artist'">
      <path d="M10 80V48a38 38 0 0 1 76-3c0 25-31 9-26 28 3 13-34 18-50 7Z" fill="var(--amber)" />
      <circle cx="32" cy="41" r="7" fill="var(--wine)" />
      <circle cx="53" cy="27" r="7" fill="var(--light-text)" />
      <path d="m50 80 28-47 12 8-29 46-16 6Z" fill="var(--wine)" />
      <path d="m78 33 8-12 12 8-8 12" fill="var(--coral)" />
    </g>
    <g v-else-if="kind === 'space'">
      <path d="M10 90V44a40 40 0 0 1 80 0v46Z" fill="var(--wine)" />
      <path d="M30 90V48a20 20 0 0 1 40 0v42Z" fill="var(--coral)" />
      <path d="M43 59h14v31H43Z" fill="var(--light-text)" />
      <path d="M4 92h92" stroke="var(--amber)" stroke-width="6" />
    </g>
    <g v-else-if="kind === 'collective'">
      <path d="M25 29h50M25 29l25 44 25-44" stroke="var(--accent-ink)" stroke-width="4" />
      <circle cx="25" cy="29" r="19" fill="var(--coral)" />
      <circle cx="75" cy="29" r="19" fill="var(--amber)" />
      <circle cx="50" cy="73" r="19" fill="var(--wine)" />
      <circle cx="50" cy="73" r="6" fill="var(--light-text)" />
    </g>
    <g v-else-if="kind === 'publisher'">
      <path d="M9 36h25l38-22v70L34 64H9Z" fill="var(--coral)" />
      <path d="M20 64h18l8 29H27Z" fill="var(--wine)" />
      <path
        d="M33 36v28M83 35q12 15 0 30"
        stroke="var(--accent-ink)"
        stroke-width="4"
        stroke-linecap="round"
      />
    </g>
    <g v-else>
      <rect x="7" y="14" width="86" height="72" rx="14" fill="var(--wine)" />
      <path d="M7 33h86" stroke="var(--coral)" stroke-width="3" />
      <circle cx="19" cy="24" r="3" fill="var(--light-text)" />
      <circle cx="30" cy="24" r="3" fill="var(--coral)" />
      <path
        d="m33 47-13 12 13 12m34-24 13 12-13 12M56 43 44 76"
        stroke="var(--light-text)"
        stroke-width="4"
        stroke-linecap="round"
        stroke-linejoin="round"
      />
    </g>
  </svg>
</template>
<style scoped>
svg {
  display: block;
  width: 100%;
  height: 100%;
  overflow: visible;
}
</style>
