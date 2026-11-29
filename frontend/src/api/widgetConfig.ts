export interface WidgetConfig {
  type: 'agenda' | 'map'
  layout: 'list' | 'grid'
  theme: 'auto' | 'light' | 'dark'
  accent: 'coral' | 'wine' | 'amber'
  density: 'comfortable' | 'compact'
  corners: 'round' | 'soft'
  limit: number
  days: number
  q: string
  category: string
  organizer: string
  place: string
  mode: string
  images: boolean
  summary: boolean
  event_ids: string
}
export const widgetDefaults: WidgetConfig = {
  type: 'agenda',
  layout: 'list',
  theme: 'auto',
  accent: 'coral',
  density: 'comfortable',
  corners: 'round',
  limit: 6,
  days: 30,
  q: '',
  category: '',
  organizer: '',
  place: '',
  mode: '',
  images: false,
  summary: true,
  event_ids: '',
}
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const modes = [
  '',
  'OfflineEventAttendanceMode',
  'OnlineEventAttendanceMode',
  'MixedEventAttendanceMode',
]
export function readWidgetConfig(params: URLSearchParams): WidgetConfig | null {
  const config = { ...widgetDefaults }
  for (const key of ['type', 'layout', 'theme', 'accent', 'density', 'corners'] as const) {
    const value = params.get(key)
    const choices = {
      type: ['agenda', 'map'],
      layout: ['list', 'grid'],
      theme: ['auto', 'light', 'dark'],
      accent: ['coral', 'wine', 'amber'],
      density: ['comfortable', 'compact'],
      corners: ['round', 'soft'],
    }
    if (value && !choices[key].includes(value)) return null
    if (value) Object.assign(config, { [key]: value })
  }
  for (const [key, max] of [
    ['limit', 12],
    ['days', 90],
  ] as const) {
    const raw = params.get(key)
    if (raw !== null) {
      const value = Number(raw)
      if (!Number.isInteger(value) || value < 1 || value > max) return null
      config[key] = value
    }
  }
  config.q = (params.get('q') || '').trim()
  if (config.q.length > 120) return null
  for (const [key, max] of [
    ['category', 180],
    ['organizer', 280],
  ] as const) {
    const value = params.get(key) || ''
    if (value && (!/^[-a-zA-Z0-9_]+$/.test(value) || value.length > max)) return null
    config[key] = value
  }
  config.place = params.get('place') || ''
  if (config.place && !uuid.test(config.place)) return null
  config.mode = params.get('mode') || ''
  if (!modes.includes(config.mode)) return null
  const ids = (params.get('event_ids') || '').split(',').filter(Boolean)
  if (ids.length > 12 || ids.some((id) => !uuid.test(id)) || new Set(ids).size !== ids.length)
    return null
  config.event_ids = ids.join(',')
  config.images = params.get('images') === 'true'
  config.summary = params.get('summary') !== 'false'
  return config
}
export function widgetUrl(config: WidgetConfig) {
  const url = new URL('/embed/', location.origin)
  for (const [key, value] of Object.entries(config))
    if (value !== '') url.searchParams.set(key, String(value))
  return url.toString()
}
