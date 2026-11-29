<script setup lang="ts">
import { t } from '../i18n'
import { onMounted, onUnmounted, ref } from 'vue'
interface InstallPrompt extends Event {
  prompt(): Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}
const promptEvent = ref<InstallPrompt | null>(null)
const installed = ref(false)
function ready(event: Event) {
  event.preventDefault()
  promptEvent.value = event as InstallPrompt
}
function complete() {
  installed.value = true
  promptEvent.value = null
}
async function install() {
  if (!promptEvent.value) return
  const event = promptEvent.value
  promptEvent.value = null
  try {
    await event.prompt()
    if ((await event.userChoice).outcome === 'accepted') installed.value = true
  } catch {
    /* The browser keeps its own install option available. */
  }
}
onMounted(() => {
  installed.value = window.matchMedia('(display-mode: standalone)').matches
  window.addEventListener('beforeinstallprompt', ready)
  window.addEventListener('appinstalled', complete)
})
onUnmounted(() => {
  window.removeEventListener('beforeinstallprompt', ready)
  window.removeEventListener('appinstalled', complete)
})
</script>
<template>
  <div v-if="!installed" class="install-app">
    <button v-if="promptEvent" type="button" @click="install">
      {{ t('Instalar Radar Cultural') }}<span aria-hidden="true">↗</span>
    </button>
    <details v-else>
      <summary>{{ t('Añadir Radar a tu pantalla') }}</summary>
      <p>
        {{
          t(
            'En iPhone o iPad, abre Compartir en Safari y elige «Añadir a pantalla de inicio». En otros navegadores, busca «Instalar» o «Añadir a pantalla de inicio» en su menú. La agenda necesita conexión para mostrar datos actuales.',
          )
        }}
      </p>
    </details>
  </div>
  <a v-else class="install-app" href="/cuenta/#notificaciones"
    >{{ t('Configurar recordatorios en Radar') }} ↗</a
  >
</template>
<style scoped>
.install-app {
  max-width: 35rem;
  font-size: 0.85rem;
  line-height: 1.6;
}
button,
summary {
  cursor: pointer;
  min-height: 44px;
  padding-block: 0.65rem;
  color: inherit;
}
button {
  background: transparent;
  border: 1px solid currentColor;
  border-radius: 0.7rem;
  padding-inline: 1rem;
}
summary {
  text-decoration: underline;
  text-underline-offset: 0.25em;
}
p {
  color: #cbc5ce;
}
</style>
