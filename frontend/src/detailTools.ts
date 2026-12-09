import { createApp, type Component } from 'vue'
import DisplayPreferences from './components/DisplayPreferences.vue'
import EventSaveControl from './components/EventSaveControl.vue'
import { initAccessibility } from './composables/useAccessibility'
import { initLanguage } from './i18n'
import './styles/accessibility.css'
function mount(component: Component, selector: string, props?: Record<string, unknown>) {
  const element = document.querySelector(selector)
  if (element) createApp(component, props).mount(element)
}
initAccessibility()
const localeLoaded = await initLanguage(document.documentElement.lang)
if (!localeLoaded) {
  document.querySelector('[data-save-event-id]')?.setAttribute('lang', 'es')
  document.querySelector('[data-display-preferences]')?.setAttribute('lang', 'es')
}
const save = document.querySelector<HTMLElement>('[data-save-event-id]')
if (save?.dataset.saveEventId)
  mount(EventSaveControl, '[data-save-event-id]', { eventId: save.dataset.saveEventId })
mount(DisplayPreferences, '[data-display-preferences]')
