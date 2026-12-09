export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface CulturalCategory {
  id: string
  name: string
  slug: string
  description: string
}

export interface CulturalPlace {
  id: string
  name: string
  slug: string
  kind: string
  address: string
  locality: string
  region: string
  country_code: string
  latitude: string | null
  longitude: string | null
  same_as: string | null
}

export interface CulturalOrganization {
  id: string
  name: string
  slug: string
  description: string
  website: string | null
  same_as: string[]
  verified: true
  public_url: string
  events_url: string
  schema_url: string
}

export interface EventScheduleItem {
  title: string
  starts_at: string
  ends_at: string | null
  position: number
  place?: CulturalPlace | null
  structured_data_warnings?: Array<'google_location_unverified' | 'google_location_address_missing'>
}

export interface CulturalEvent {
  id: string
  slug: string
  title: string
  event_kind: 'occurrence' | 'series' | 'festival'
  parent: { id: string; slug: string; title: string; url: string } | null
  occurrences_url: string
  previous_start_dates: string[]
  work: { id: string; title: string; description: string; source_url: string } | null
  performers: Array<{
    id: string
    name: string
    schema_type: 'Person' | 'PerformingGroup'
    source_url: string
  }>
  accessibility: string
  publisher: CulturalOrganization | null
  contribution_role: 'organizer' | 'public_source'
  summary: string
  description: string
  language_code: string | null
  time_zone: string | null
  starts_at: string
  ends_at: string | null
  event_status: 'EventScheduled' | 'EventCancelled' | 'EventPostponed' | 'EventRescheduled'
  attendance_mode:
    'OfflineEventAttendanceMode' | 'OnlineEventAttendanceMode' | 'MixedEventAttendanceMode'
  admission_type: 'free' | 'paid'
  admission_options: Array<{
    name: string
    price: string | number
    price_currency: string
    url?: string
    availability?:
      'InStock' | 'SoldOut' | 'PreOrder' | 'LimitedAvailability' | 'OnlineOnly' | 'OfflineOnly'
  }>
  place: CulturalPlace | null
  location_details: string
  online_url: string | null
  organizer: CulturalOrganization | { name: string }
  categories: CulturalCategory[]
  audiences: CulturalCategory[]
  schedule: EventScheduleItem[]
  links: Array<{ label: string; url: string }>
  image: {
    url: string
    license: 'CC0-1.0' | 'CC-BY-4.0' | 'CC-BY-SA-4.0'
    credit: string
    source_url: string
  } | null
  source_url: string
  description_license: 'CC0-1.0' | 'permission-recorded'
  license_url: string | null
  schema_url: string
  rdf_url: string
  calendar_url: string
  updated_at: string
}

export interface EventQuery {
  event_ids?: string
  event_kind?: 'occurrence' | 'series' | 'festival'
  q?: string
  category?: string
  audience?: string
  place?: string
  organizer?: string
  from?: string
  not_finished_at?: string
  to?: string
  updated_since?: string
  status?: CulturalEvent['event_status']
  has_image?: boolean
  attendance_mode?: CulturalEvent['attendance_mode']
  ordering?: 'starts_at' | '-starts_at' | 'updated_at' | '-updated_at'
  page?: number
  page_size?: number
}

export interface CurrentUser {
  id: string
  username: string
  email: string
  public_name: string
  account_type: 'person' | 'organization'
  is_organizer: boolean
  email_verified?: boolean
}

export interface PublicLegalProfile {
  controller_name: string
  controller_address: string
  contact_email: string
}

export interface AccountCapabilities {
  organization_requests_enabled?: boolean
  terms_version?: string
  privacy_version?: string
  legal?: PublicLegalProfile | null
  registration_enabled: boolean
  contributions_enabled: boolean
  site_integrations_enabled?: boolean
  proposals_enabled?: boolean
  email_delivery_enabled?: boolean
  account_security_enabled?: boolean
}

export interface DraftPlace {
  name: string
  address?: string
  locality?: string
  region?: string
  country_code: string
  latitude: number | string
  longitude: number | string
}

export interface EventDraftInput {
  publisher_id?: string | null
  organizer_id?: string | null
  event_kind?: 'occurrence' | 'series' | 'festival'
  parent_id?: string | null
  contribution_role?: 'organizer' | 'public_source'
  external_organizer_name?: string
  language_code?: string
  accessibility?: string
  title: string
  summary: string
  description: string
  starts_at: string
  ends_at?: string | null
  time_zone: string
  attendance_mode: CulturalEvent['attendance_mode']
  place?: DraftPlace | null
  location_details?: string
  online_url?: string
  source_url: string
  admission_type?: CulturalEvent['admission_type']
  admission_options?: CulturalEvent['admission_options']
  category_ids?: string[]
}

export interface OwnEvent extends EventDraftInput {
  id: string
  slug: string
  publication_status: 'draft' | 'in_review' | 'published' | 'archived'
}

export interface NearbyEvent extends CulturalEvent {
  distance_km: number
}

export class RadarApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly details: unknown,
  ) {
    super(message)
    this.name = 'RadarApiError'
  }
}

const PUBLIC_BACKEND_HOSTS = new Set(['radarcultural.mx', 'test.radarcultural.mx'])
const API_ROOT = PUBLIC_BACKEND_HOSTS.has(window.location.hostname) ? '/backend/api/v1' : '/api/v1'

function errorMessage(body: unknown): string {
  if (typeof body === 'object' && body !== null) {
    const errors = (body as { errors?: unknown }).errors
    if (errors && typeof errors === 'object') {
      const first = Object.values(errors)[0]
      if (Array.isArray(first) && typeof first[0] === 'string') return first[0].slice(0, 600)
    }
    const value = Object.values(body)[0]
    if (typeof value === 'string') return value
    if (Array.isArray(value) && typeof value[0] === 'string') return value[0]
  }
  return 'Radar Cultural no pudo completar la solicitud.'
}

async function fetchJson<T>(
  path: string,
  options: RequestInit,
  outerSignal?: AbortSignal,
): Promise<T> {
  const controller = new AbortController()
  const cancel = () => controller.abort()
  if (outerSignal?.aborted) controller.abort()
  outerSignal?.addEventListener('abort', cancel, { once: true })
  let timedOut = false
  const timer = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, 15000)
  try {
    const response = await fetch(`${API_ROOT}${path}`, { ...options, signal: controller.signal })
    if (response.status === 204) return undefined as T
    if (!response.headers.get('content-type')?.includes('json')) {
      throw new RadarApiError(
        'La API no devolvió JSON. Comprueba que el backend y el proxy estén disponibles y vuelve a intentar.',
        response.status || 502,
        null,
      )
    }
    let body: unknown
    try {
      body = await response.json()
    } catch {
      throw new RadarApiError(
        'La respuesta de la API no se pudo leer. Vuelve a intentar.',
        502,
        null,
      )
    }
    if (!response.ok) {
      const retry = response.headers.get('Retry-After')
      const message =
        response.status === 429
          ? `Se alcanzó el límite de consultas. ${retry && /^\d+$/.test(retry) ? `Espera ${retry} segundos antes de reintentar.` : 'Espera antes de volver a intentar.'}`
          : response.status >= 500
            ? 'El servicio no está disponible. Vuelve a intentar en unos momentos.'
            : errorMessage(body)
      throw new RadarApiError(message, response.status, body)
    }
    if (typeof body !== 'object' || body === null)
      throw new RadarApiError(
        'La API devolvió una respuesta inesperada. Vuelve a intentar.',
        502,
        body,
      )
    return body as T
  } catch (cause) {
    if (outerSignal?.aborted) throw cause
    if (cause instanceof RadarApiError) throw cause
    throw new RadarApiError(
      timedOut
        ? options.method && options.method !== 'GET'
          ? 'No se confirmó la respuesta a tiempo. Comprueba el estado antes de volver a enviar.'
          : 'La consulta tardó demasiado. Comprueba la conexión y vuelve a intentar.'
        : 'No hay conexión con el servicio. Comprueba la red y vuelve a intentar.',
      0,
      null,
    )
  } finally {
    clearTimeout(timer)
    outerSignal?.removeEventListener('abort', cancel)
  }
}

export function requestJson<T>(
  path: string,
  signal?: AbortSignal,
  credentials: RequestCredentials = 'same-origin',
): Promise<T> {
  return fetchJson<T>(path, { headers: { Accept: 'application/json' }, credentials }, signal)
}

export async function mutateJson<T>(
  path: string,
  method: 'POST' | 'PATCH' | 'DELETE',
  data?: unknown,
): Promise<T> {
  const { csrfToken } = await requestJson<{ csrfToken: string }>('/auth/csrf/')
  return fetchJson<T>(path, {
    method,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken,
    },
    body: JSON.stringify(data ?? {}),
  })
}

function queryString(query: EventQuery): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  const encoded = params.toString()
  return encoded ? `?${encoded}` : ''
}

export function listEvents(query: EventQuery = {}, signal?: AbortSignal) {
  return requestJson<PaginatedResponse<CulturalEvent>>(
    `/events/${queryString(query)}`,
    signal,
    'omit',
  )
}

export function getEvent(slug: string, signal?: AbortSignal) {
  return requestJson<CulturalEvent>(`/events/${encodeURIComponent(slug)}/`, signal, 'omit')
}
export function listEventOccurrences(slug: string, page = 1, signal?: AbortSignal) {
  return requestJson<PaginatedResponse<CulturalEvent>>(
    `/events/${encodeURIComponent(slug)}/occurrences/?page=${page}&page_size=12`,
    signal,
    'omit',
  )
}

export function listCategories(page = 1, signal?: AbortSignal) {
  return requestJson<PaginatedResponse<CulturalCategory>>(
    `/categories/?page=${page}&page_size=100`,
    signal,
    'omit',
  )
}

export function listAudiences(signal?: AbortSignal) {
  return requestJson<PaginatedResponse<CulturalCategory>>('/audiences/', signal, 'omit')
}

export function listPlaces(signal?: AbortSignal) {
  return requestJson<PaginatedResponse<CulturalPlace>>('/places/', signal, 'omit')
}

export function searchPlaces(query: string, signal?: AbortSignal) {
  return requestJson<PaginatedResponse<CulturalPlace>>(
    `/places/?q=${encodeURIComponent(query.slice(0, 120))}&page_size=20`,
    signal,
    'omit',
  )
}

export function nearbyEvents(
  lat: number,
  lon: number,
  radiusKm = 50,
  page = 1,
  signal?: AbortSignal,
) {
  const params = new URLSearchParams({
    lat: String(lat),
    lon: String(lon),
    radius_km: String(radiusKm),
    page: String(page),
    page_size: '30',
  })
  return requestJson<PaginatedResponse<NearbyEvent>>(`/events/nearby/?${params}`, signal, 'omit')
}

export function currentUser() {
  return requestJson<CurrentUser>('/auth/me/')
}

export function accountCapabilities() {
  return requestJson<AccountCapabilities>('/auth/capabilities/', undefined, 'omit')
}

export function registerPerson(data: {
  username: string
  email: string
  password: string
  public_name: string
  accept_terms: boolean
  privacy_acknowledged: boolean
  terms_version: string
  privacy_version: string
}) {
  return mutateJson<CurrentUser>('/auth/register/', 'POST', data)
}

export function loginPerson(data: { email: string; password: string }) {
  return mutateJson<CurrentUser>('/auth/login/', 'POST', data)
}

export function logoutPerson() {
  return mutateJson<void>('/auth/logout/', 'POST')
}

export function enableOrganizer() {
  return mutateJson<CurrentUser>('/auth/organizer/', 'POST')
}

export function listOwnEvents(page = 1) {
  return requestJson<PaginatedResponse<OwnEvent>>(`/me/events/?page=${page}`)
}

export function createDraft(data: EventDraftInput) {
  return mutateJson<OwnEvent>('/me/events/', 'POST', data)
}

export function updateDraft(id: string, data: EventDraftInput) {
  return mutateJson<OwnEvent>(`/me/events/${encodeURIComponent(id)}/`, 'PATCH', data)
}

export function submitDraft(id: string, confirmsAccuracy: boolean, confirmsRights: boolean) {
  return mutateJson<{ id: string; publication_status: OwnEvent['publication_status'] }>(
    `/me/events/${encodeURIComponent(id)}/submit/`,
    'POST',
    { confirms_accuracy: confirmsAccuracy, confirms_rights: confirmsRights },
  )
}

export function listOrganizations(signal?: AbortSignal) {
  return requestJson<PaginatedResponse<CulturalOrganization>>('/organizations/', signal, 'omit')
}

export function discardDraft(id: string) {
  return mutateJson<void>(`/me/events/${encodeURIComponent(id)}/`, 'DELETE')
}
