<script setup lang="ts">
import { t } from '../i18n'
import { useTheme } from '../composables/useTheme'
const { theme, toggleTheme } = useTheme()
</script>

<template>
  <button
    class="theme-toggle"
    type="button"
    :aria-label="t(theme === 'dark' ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro')"
    @click="toggleTheme"
  >
    <svg v-if="theme === 'dark'" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path
        d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"
      />
    </svg>
    <svg v-else viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M20.2 15.5A8.7 8.7 0 0 1 8.5 3.8a8.8 8.8 0 1 0 11.7 11.7Z" />
    </svg>
    <span>{{ t(theme === 'dark' ? 'Claro' : 'Oscuro') }}</span>
  </button>
</template>

<style scoped>
.theme-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  min-height: 2.6rem;
  padding: 0.25rem;
  border: 0;
  background: transparent;
  color: var(--text-soft);
  font-size: 0.82rem;
  font-weight: 650;
}
.theme-toggle:hover {
  color: var(--text);
}
.theme-toggle svg {
  width: 1.15rem;
  height: 1.15rem;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
  stroke-linejoin: round;
}
@media (max-width: 550px) {
  .theme-toggle span {
    display: none;
  }
  .theme-toggle {
    width: 2.6rem;
    justify-content: center;
  }
}
</style>
