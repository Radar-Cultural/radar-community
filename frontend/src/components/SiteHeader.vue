<script setup lang="ts">
import { t } from '../i18n'
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import BrandMark from './BrandMark.vue'
import ThemeToggle from './ThemeToggle.vue'
import DisplayPreferences from './DisplayPreferences.vue'
const preferences = ref<InstanceType<typeof DisplayPreferences> | null>(null)
defineProps<{ home?: boolean }>()
const root = ref<HTMLElement | null>(null)
const menuButton = ref<HTMLButtonElement | null>(null)
const menuOpen = ref(false)
const path = window.location.pathname
const links = [
  ['Agenda', '/agenda/'],
  ['Mapa', '/mapa/'],
  ['Publicar', '/publicar/'],
  ['Widgets', '/widgets/'],
  ['Colaborar', '/colaborar/'],
] as const
function openPreferences() {
  closeMenu()
  preferences.value?.open()
}
function closeMenu() {
  menuOpen.value = false
}
async function toggleMenu() {
  menuOpen.value = !menuOpen.value
  if (menuOpen.value) {
    await nextTick()
    if (menuOpen.value) root.value?.querySelector<HTMLAnchorElement>('.site-nav a[href]')?.focus()
  }
}
function keydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && menuOpen.value) {
    closeMenu()
    menuButton.value?.focus()
  }
}
function outside(event: PointerEvent) {
  if (!root.value?.contains(event.target as Node)) closeMenu()
}
function focusout(event: FocusEvent) {
  if (!root.value?.contains(event.relatedTarget as Node)) closeMenu()
}
onMounted(() => {
  document.addEventListener('keydown', keydown)
  document.addEventListener('pointerdown', outside)
})
onUnmounted(() => {
  document.removeEventListener('keydown', keydown)
  document.removeEventListener('pointerdown', outside)
})
</script>
<template>
  <header ref="root" class="site-header" @focusout="focusout">
    <div class="site-header__inner">
      <BrandMark />
      <nav
        id="site-navigation"
        class="site-nav"
        :class="{ 'site-nav--open': menuOpen }"
        :aria-label="t('Principal')"
      >
        <a
          v-for="[label, href] in links"
          :key="href"
          :href="href"
          :aria-current="path === href ? 'page' : undefined"
          @click="closeMenu"
          >{{ t(label) }}<span aria-hidden="true">↗</span></a
        >
        <button class="mobile-preferences" type="button" @click="openPreferences">
          {{ t('Idioma y accesibilidad') }}
        </button>
      </nav>
      <div class="site-header__actions">
        <DisplayPreferences ref="preferences" />
        <ThemeToggle />
        <a
          class="site-header__account"
          href="/cuenta/"
          :aria-label="t('Abrir mi cuenta')"
          :aria-current="path === '/cuenta/' ? 'page' : undefined"
          ><svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <circle cx="12" cy="8" r="3.5" />
            <path d="M5 21v-2a7 7 0 0 1 14 0v2" /></svg
          ><span>{{ t('Mi cuenta') }} </span></a
        >
        <button
          ref="menuButton"
          class="menu-toggle"
          type="button"
          :aria-expanded="menuOpen"
          aria-controls="site-navigation"
          :aria-label="t(menuOpen ? 'Cerrar menú' : 'Abrir menú')"
          @click="toggleMenu"
        >
          <span></span><span></span>
        </button>
      </div>
    </div>
  </header>
</template>
<style scoped>
.mobile-preferences {
  display: none;
}
.site-header {
  position: sticky;
  z-index: 100;
  top: max(0.75rem, env(safe-area-inset-top));
  width: min(calc(100% - 2.5rem), 90rem);
  margin: 1rem auto 0;
  border: 1px solid var(--line);
  border-radius: 1.4rem;
  background: var(--surface);
  box-shadow: 0 0.5rem 2.5rem rgb(18 17 22/0.07);
}
@supports (backdrop-filter: blur(18px)) {
  .site-header {
    background: color-mix(in srgb, var(--surface) 94%, transparent);
    backdrop-filter: blur(18px);
  }
}
.site-header__inner {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 1.5rem;
  min-height: 4.7rem;
  padding: 0.55rem 1.1rem;
}
.site-header :deep(.brand) {
  font-size: 1.35rem;
  letter-spacing: -0.055em;
}
.site-header :deep(.brand__symbol) {
  width: 2.3rem;
  height: 2.3rem;
}
.site-nav,
.site-header__actions {
  display: flex;
  align-items: center;
}
.site-nav {
  gap: 0.25rem;
}
.site-nav a {
  position: relative;
  padding: 0.8rem 0.85rem;
  color: var(--text-soft);
  border-radius: 0.8rem;
  font-size: 0.85rem;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
}
.site-nav a > span {
  display: none;
}
.site-nav a::before {
  content: '';
  position: absolute;
  inset: 0;
  background: var(--canvas);
  border: 1px solid var(--line);
  border-radius: inherit;
  z-index: -1;
  opacity: 0;
  transform: scale(0.88);
  transition:
    transform 320ms var(--ease-out),
    opacity 320ms var(--ease-out);
}
.site-nav a:hover,
.site-nav a[aria-current] {
  color: var(--text);
}
.site-nav a:hover::before,
.site-nav a[aria-current]::before {
  opacity: 1;
  transform: scale(1);
}
.site-header__actions {
  justify-self: end;
  gap: 0.5rem;
}
.site-header :deep(.theme-toggle) {
  min-width: 44px;
  min-height: 44px;
  justify-content: center;
  border-radius: 0.8rem;
}
.site-header :deep(.theme-toggle span) {
  display: none;
}
.site-header__account {
  display: flex;
  gap: 0.6rem;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 0.65rem 0.85rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.8rem;
  font-size: 0.8rem;
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
}
.site-header__account svg {
  width: 1.15rem;
  height: 1.15rem;
  stroke: currentColor;
  stroke-width: 1.6;
}
.site-header__account:hover {
  background: var(--canvas);
}
.menu-toggle {
  display: none;
  width: 44px;
  height: 44px;
  padding: 0.7rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.8rem;
  background: transparent;
}
.menu-toggle span {
  display: block;
  height: 2px;
  margin-block: 0.3rem;
  background: var(--text);
  transition: transform 320ms var(--ease-out);
}
.menu-toggle[aria-expanded='true'] span:first-child {
  transform: translateY(3.4px) rotate(45deg);
}
.menu-toggle[aria-expanded='true'] span:last-child {
  transform: translateY(-3.4px) rotate(-45deg);
}
@media (max-width: 1100px) {
  .mobile-preferences {
    display: block;
    min-height: 44px;
    font: inherit;
  }
  .site-header__inner {
    grid-template-columns: 1fr auto;
  }
  .menu-toggle {
    display: block;
  }
  .site-nav {
    position: absolute;
    top: calc(100% + 0.6rem);
    right: 0;
    left: 0;
    display: none;
    flex-direction: column;
    align-items: stretch;
    gap: 0.4rem;
    padding: 1rem;
    border: 1px solid var(--line);
    border-radius: 1.4rem;
    background: var(--surface);
    box-shadow: var(--shadow);
    max-height: calc(100dvh - 8rem);
    overflow: auto;
  }
  .site-nav--open {
    display: flex;
    animation: menu-enter 320ms var(--ease-out);
  }
  .site-nav a {
    display: flex;
    justify-content: space-between;
    padding: 1rem;
    font-size: 1rem;
    background: var(--canvas);
  }
  .site-nav a > span {
    display: block;
  }
  .site-nav a[aria-current] {
    color: var(--accent-ink);
    border: 1px solid var(--line-strong);
  }
}
@keyframes menu-enter {
  from {
    transform: translateY(-8px);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}
@media (max-width: 620px) {
  .site-header {
    width: calc(100% - 1.5rem);
    margin-top: 0.75rem;
    border-radius: 1.2rem;
  }
  .site-header__inner {
    gap: 0.25rem;
    padding: 0.4rem 0.65rem;
    min-height: 4.2rem;
  }
  .site-header :deep(.brand) {
    font-size: 1.15rem;
  }
  .site-header :deep(.brand__symbol) {
    width: 2.1rem;
    height: 2.1rem;
  }
  .site-header__actions {
    gap: 0.15rem;
  }
  .site-header__account {
    width: 44px;
    padding: 0.6rem;
  }
  .site-header__account > span {
    display: none;
  }
}
@media (max-width: 480px) {
  .site-header :deep(.brand > span) {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
  .site-header :deep(.brand__symbol) {
    width: 2.3rem;
    height: 2.3rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  *,
  *::before {
    animation: none !important;
    transition: none !important;
  }
}
</style>
