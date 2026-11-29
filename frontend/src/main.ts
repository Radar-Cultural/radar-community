import './styles/accessibility.css'
import { createApp } from 'vue'
import App from './App.vue'
import { initLanguage } from './i18n'
import { initAccessibility } from './composables/useAccessibility'
import './styles/base.css'
import './styles/flows.css'

initAccessibility()
await initLanguage()
createApp(App).mount('#app')

if (
  import.meta.env.PROD &&
  'serviceWorker' in navigator &&
  window.location.pathname !== '/embed/'
) {
  window.addEventListener(
    'load',
    () => {
      void navigator.serviceWorker.register('/sw.js').catch(() => {
        /* Browsing works without installation. */
      })
    },
    { once: true },
  )
}
