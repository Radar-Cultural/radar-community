<script setup lang="ts">
import { t } from '../i18n'
defineProps<{ text: string }>()
</script>

<template>
  <div class="request-loader" role="status" aria-live="polite">
    <svg class="request-loader__radar" viewBox="0 0 40 40" aria-hidden="true" focusable="false">
      <circle cx="20" cy="20" r="16" />
      <circle cx="20" cy="20" r="10" />
      <circle class="request-loader__point" cx="20" cy="20" r="2" />
      <path class="request-loader__sweep" d="M20 20V4" />
    </svg>
    <span>{{ t(text) }}</span>
  </div>
</template>

<style scoped>
.request-loader {
  display: inline-flex;
  align-items: center;
  gap: 0.9rem;
  color: var(--text-soft);
}
.request-loader__radar {
  flex: none;
  width: 2.5rem;
  height: 2.5rem;
  padding: 0.1rem;
  border-radius: 50%;
  background: var(--dark-canvas);
  color: var(--coral);
  fill: none;
  stroke: currentColor;
  stroke-width: 1;
}
.request-loader__point {
  fill: currentColor;
  stroke: none;
}
.request-loader__sweep {
  transform-origin: 20px 20px;
  stroke-linecap: round;
  stroke-width: 1.8;
}
@keyframes request-sweep {
  to {
    transform: rotate(360deg);
  }
}
@media (prefers-reduced-motion: no-preference) {
  .request-loader__sweep {
    animation: request-sweep 1.8s linear infinite;
  }
}
</style>
