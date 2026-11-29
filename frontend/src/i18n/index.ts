import { ref } from 'vue'

export type Language = 'es' | 'en' | 'fr' | 'pt'
const valid = (value: string): value is Language => ['es', 'en', 'fr', 'pt'].includes(value)
const cookie =
  document.cookie
    .split('; ')
    .find((row) => row.startsWith('django_language='))
    ?.split('=')[1] || ''
const selected = valid(cookie) ? cookie : 'es'
export const language = ref<Language>(selected)
let messages: Record<string, string> = {}
const loaders = {
  en: () => import('./en.json'),
  fr: () => import('./fr.json'),
  pt: () => import('./pt.json'),
}
export function t(source: string): string {
  return language.value === 'es' ? source : messages[source] || source
}
export async function setLanguage(value: string) {
  if (!valid(value)) return
  messages = value === 'es' ? {} : (await loaders[value]()).default
  language.value = value
  document.documentElement.lang = value
  document.cookie = `django_language=${value}; Path=/; Max-Age=31536000; SameSite=Lax${location.protocol === 'https:' ? '; Secure' : ''}`
  window.dispatchEvent(new Event('radar-language-change'))
}
export async function initLanguage() {
  await setLanguage(language.value)
  document.addEventListener('change', async (event) => {
    const target = event.target
    if (target instanceof HTMLSelectElement && target.name === 'language') {
      await setLanguage(target.value)
      location.reload()
    }
  })
  document.addEventListener(
    'toggle',
    () => {
      for (const select of document.querySelectorAll<HTMLSelectElement>('select[name=language]'))
        select.value = language.value
    },
    true,
  )
}
