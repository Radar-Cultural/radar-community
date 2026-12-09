import { createApp } from 'vue'
import EventLocationMap from './components/EventLocationMap.vue'
import { initTheme, useTheme } from './composables/useTheme'
import { initLanguage } from './i18n'

const element = document.querySelector<HTMLElement>('[data-event-location-map]')
if (element) {
  const localeLoaded = await initLanguage(document.documentElement.lang)
  if (!localeLoaded) element.lang = 'es'
  const lat = Number(element.dataset.lat),
    lon = Number(element.dataset.lon)
  if (Number.isFinite(lat) && Number.isFinite(lon) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180) {
    initTheme()
    const { theme, setTheme } = useTheme()
    const app = createApp(EventLocationMap, {
      lat,
      lon,
      label: element.dataset.label || '',
      demo: element.dataset.demo === 'true',
    })
    app.mount(element)
    const observer = new MutationObserver(() => {
      const next = document.documentElement.dataset.theme
      if ((next === 'light' || next === 'dark') && theme.value !== next) setTheme(next)
    })
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-theme'],
    })
    window.addEventListener(
      'pagehide',
      () => {
        observer.disconnect()
        app.unmount()
      },
      { once: true },
    )
  }
}
