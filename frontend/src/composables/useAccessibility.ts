import { reactive } from 'vue'
export const accessibility = reactive({
  text: 'normal',
  contrast: false,
  motion: false,
  links: false,
})
export function applyAccessibility() {
  const root = document.documentElement
  root.dataset.textSize = accessibility.text
  root.toggleAttribute('data-high-contrast', accessibility.contrast)
  root.toggleAttribute('data-reduce-motion', accessibility.motion)
  root.toggleAttribute('data-underline-links', accessibility.links)
  try {
    localStorage.setItem('radar-accessibility', JSON.stringify(accessibility))
  } catch {
    /* Preferences work for this visit. */
  }
  window.dispatchEvent(new Event('radar-accessibility-change'))
}
export function initAccessibility() {
  try {
    const stored = JSON.parse(localStorage.getItem('radar-accessibility') || '{}')
    accessibility.text = ['normal', 'large', 'larger'].includes(stored.text)
      ? stored.text
      : 'normal'
    for (const key of ['contrast', 'motion', 'links'] as const)
      accessibility[key] = stored[key] === true
  } catch {
    /* Defaults. */
  }
  applyAccessibility()
}
export function resetAccessibility() {
  Object.assign(accessibility, { text: 'normal', contrast: false, motion: false, links: false })
  applyAccessibility()
}
