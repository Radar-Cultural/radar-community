import { readonly, ref } from 'vue'

export type Theme = 'light' | 'dark'

const theme = ref<Theme>('light')
let initialized = false

function applyTheme(nextTheme: Theme) {
  theme.value = nextTheme
  document.documentElement.dataset.theme = nextTheme
  document.documentElement.style.colorScheme = nextTheme
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute('content', nextTheme === 'dark' ? '#0b0a0f' : '#faf8f5')
}

export function initTheme() {
  if (initialized) return
  initialized = true
  let stored: string | null = null
  try {
    stored = window.localStorage.getItem('radar-theme')
  } catch {
    /* Storage may be blocked. Theme still works in memory. */
  }
  const preferred = 'light'
  applyTheme(stored === 'light' || stored === 'dark' ? stored : preferred)
}

export function useTheme() {
  function toggleTheme() {
    const nextTheme: Theme = theme.value === 'dark' ? 'light' : 'dark'
    applyTheme(nextTheme)
    try {
      window.localStorage.setItem('radar-theme', nextTheme)
    } catch {
      /* Keep the chosen theme for this page. */
    }
  }

  return { theme: readonly(theme), toggleTheme, setTheme: applyTheme }
}
