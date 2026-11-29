import { reactive } from 'vue'
import {
  currentUser,
  mutateJson,
  requestJson,
  type CulturalEvent,
  type PaginatedResponse,
} from './radar'
export interface SavedEvent {
  event: CulturalEvent
  reminder_minutes: number | null
}
export interface NotificationSettings {
  enabled: boolean
  available: boolean
  public_key: string
  privacy_version: string
  language: string
  default_minutes: number
}
export interface Device {
  id: string
  created_at: string
}
export interface Notice {
  id: string
  title: string
  body: string
  url: string
  created_at: string
}
export const savedState = reactive({
  userId: '',
  defaultMinutes: 60,
  ready: false,
  events: {} as Record<string, SavedEvent>,
})
let initializing: Promise<void> | null = null
export function initializeSaved(force = false): Promise<void> {
  if (initializing && !force) return initializing
  initializing = (async () => {
    const user = await currentUser().catch(() => null)
    savedState.userId = user?.id || ''
    savedState.events = {}
    if (user) {
      savedState.defaultMinutes = (await notificationSettings()).default_minutes
      for (let page = 1; page <= 5; page++) {
        const result = await requestJson<PaginatedResponse<SavedEvent>>(
          `/me/bookmarks/?page_size=100&page=${page}`,
        )
        for (const row of result.results) savedState.events[row.event.id] = row
        if (!result.next) break
      }
    }
    savedState.ready = true
  })().finally(() => {
    initializing = null
  })
  return initializing
}
export const notificationSettings = () =>
  requestJson<NotificationSettings>('/me/notifications/settings/')
export const updateNotificationSettings = (data: Partial<NotificationSettings>) =>
  mutateJson<NotificationSettings>('/me/notifications/settings/', 'PATCH', data)
export const devices = () =>
  requestJson<PaginatedResponse<Device>>('/me/notifications/subscriptions/')
export const notices = () => requestJson<PaginatedResponse<Notice>>('/me/notifications/')
export const removeDevice = (id: string) =>
  mutateJson<void>(`/me/notifications/subscriptions/${id}/`, 'DELETE')
export async function saveEvent(eventId: string, minutes: number | null) {
  await mutateJson('/me/bookmarks/', 'POST', { event_id: eventId, reminder_minutes: minutes })
  await initializeSaved(true)
}
export async function unsaveEvent(eventId: string) {
  await mutateJson(`/me/bookmarks/${eventId}/`, 'DELETE')
  delete savedState.events[eventId]
}
export async function disconnectThisDevice() {
  const registration =
    'serviceWorker' in navigator ? await navigator.serviceWorker.getRegistration('/') : null
  const subscription = await registration?.pushManager.getSubscription()
  const id = localStorage.getItem('radar-push-device')
  if (id) await removeDevice(id).catch(() => undefined)
  await subscription?.unsubscribe()
  localStorage.removeItem('radar-push-device')
}
