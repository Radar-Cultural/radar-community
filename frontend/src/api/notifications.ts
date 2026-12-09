import { reactive } from 'vue'
import {
  currentUser,
  RadarApiError,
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
let loadVersion = 0
let bookmarkMutationVersion = 0
function clearSaved() {
  Object.assign(savedState, { userId: '', defaultMinutes: 60, ready: false, events: {} })
}
export function initializeSaved(force = false): Promise<void> {
  if (initializing && !force) return initializing
  const version = ++loadVersion
  const mutationVersion = bookmarkMutationVersion
  initializing = (async () => {
    const user = await currentUser().catch((error: unknown) => {
      if (error instanceof RadarApiError && [401, 403].includes(error.status)) return null
      if (version === loadVersion) clearSaved()
      throw error
    })
    if (version !== loadVersion) return
    if (!user) {
      clearSaved()
      savedState.ready = true
      return
    }
    if (savedState.userId !== user.id) clearSaved()
    const settings = await notificationSettings()
    if (version !== loadVersion) return
    const events: Record<string, SavedEvent> = {}
    for (let page = 1; page <= 5; page++) {
      const result = await requestJson<PaginatedResponse<SavedEvent>>(
        `/me/bookmarks/?page_size=100&page=${page}`,
      )
      if (version !== loadVersion) return
      for (const row of result.results) events[row.event.id] = row
      if (!result.next) break
    }
    if (mutationVersion !== bookmarkMutationVersion) {
      await initializeSaved(true)
      return
    }
    Object.assign(savedState, {
      userId: user.id,
      defaultMinutes: settings.default_minutes,
      events,
      ready: true,
    })
  })().finally(() => {
    if (version === loadVersion) initializing = null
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
  bookmarkMutationVersion++
  delete savedState.events[eventId]
}
export interface DeviceDisconnectionResult {
  serverRevoked: boolean
  localCleared: boolean
}
export async function disconnectThisDevice(
  expectedId?: string,
): Promise<DeviceDisconnectionResult> {
  let trackedId: string | null = null
  let idKnown = false
  try {
    trackedId = localStorage.getItem('radar-push-device')
    idKnown = true
  } catch {
    // The local subscription can still be cleared when storage cannot be read.
  }
  const id = expectedId ?? trackedId
  const localTargetMatches = expectedId === undefined || (idKnown && expectedId === trackedId)
  let localCleared = localTargetMatches
  let subscription: PushSubscription | null | undefined
  try {
    if (localTargetMatches) {
      const registration =
        'serviceWorker' in navigator ? await navigator.serviceWorker.getRegistration('/') : null
      subscription = await registration?.pushManager.getSubscription()
    }
    if (idKnown && localStorage.getItem('radar-push-device') !== id) {
      subscription = null
      localCleared = false
    }
  } catch {
    subscription = null
    localCleared = false
  }
  let serverRevoked = false
  if (id) {
    try {
      await removeDevice(id)
      serverRevoked = true
    } catch {
      // Cleanup remains best effort for logout; callers receive the actual outcome.
    }
  }
  try {
    await subscription?.unsubscribe()
  } catch {
    localCleared = false
  }
  try {
    if (!localTargetMatches || (idKnown && localStorage.getItem('radar-push-device') !== id))
      localCleared = false
    else localStorage.removeItem('radar-push-device')
  } catch {
    localCleared = false
  }
  return { serverRevoked, localCleared }
}
