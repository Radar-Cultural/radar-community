import { createApp } from 'vue'
import App from './App.vue'
import './styles/base.css'
import './styles/flows.css'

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
