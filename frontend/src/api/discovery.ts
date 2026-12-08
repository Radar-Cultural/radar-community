import {
  requestJson,
  mutateJson,
  type CulturalEvent,
  type EventQuery,
  type NearbyEvent,
} from './radar'

export interface DiscoveryEvent extends CulturalEvent {
  recommendation_reason?: string
  distance_km?: number
}

export interface DiscoveryPage {
  count: number
  mode: 'random' | 'personalized'
  sampled: boolean
  next: string | null
  area?: 'puebla' | 'selected' | null
  local_count?: number
  results: DiscoveryEvent[]
}

export interface Preferences {
  enabled: boolean
  category_ids: string[]
  place_ids: string[]
  attendance_modes: CulturalEvent['attendance_mode'][]
  languages: string[]
}

function params(values: Record<string, unknown>) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(values)) {
    if (value !== undefined && value !== '') query.set(key, String(value))
  }
  return query.toString()
}

export function discoverEvents(
  query: Omit<EventQuery, 'ordering' | 'page'>,
  cursor: string | null,
  signal?: AbortSignal,
  mode: 'auto' | 'random' = 'auto',
) {
  // A cursor is opaque. Never fetch a next URL supplied by a different host.
  return requestJson<DiscoveryPage>(
    `/events/discover/?${cursor ? params({ cursor }) : params({ ...query, mode })}`,
    signal,
    mode === 'random' ? 'omit' : 'same-origin',
  )
}

export function nearbyDiscovery(
  query: {
    lat: number
    lon: number
    radius_km: number
    from: string
    to: string
    q?: string
    category?: string
    attendance_mode?: string
    proximity_order: 'starts_at' | 'distance'
    page: number
    page_size?: number
  },
  signal?: AbortSignal,
) {
  return requestJson<{ count: number; next: string | null; results: NearbyEvent[] }>(
    `/events/nearby/?${params({ ...query, page_size: query.page_size ?? 12 })}`,
    signal,
    'omit',
  )
}

export function ownPreferences() {
  return requestJson<Preferences>('/me/preferences/')
}

export function savePreferences(value: Preferences) {
  return mutateJson<Preferences>('/me/preferences/', 'PATCH', value)
}

export function deletePreferences() {
  return mutateJson<void>('/me/preferences/', 'DELETE')
}

export function randomHighlights(signal?: AbortSignal) {
  return requestJson<DiscoveryPage>('/events/discover/?mode=random&page_size=8', signal, 'omit')
}

export function homeHighlights(signal?: AbortSignal, position?: { lat: number; lon: number }) {
  return requestJson<DiscoveryPage>(
    `/events/discover/?${params({ context: 'home', mode: 'auto', page_size: 8, ...position, ...(position ? { radius_km: 50 } : {}) })}`,
    signal,
    'same-origin',
  )
}
