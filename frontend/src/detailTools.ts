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
await initLanguage()
const save = document.querySelector<HTMLElement>('[data-save-event-id]')
if (save?.dataset.saveEventId)
  mount(EventSaveControl, '[data-save-event-id]', { eventId: save.dataset.saveEventId })
mount(DisplayPreferences, '[data-display-preferences]')
