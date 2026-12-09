<script setup lang="ts">
import { t } from '../i18n'
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { mutateJson } from '../api/radar'
import {
  devices,
  disconnectThisDevice,
  initializeSaved,
  notices,
  notificationSettings,
  removeDevice,
  savedState,
  unsaveEvent,
  updateNotificationSettings,
  type Device,
  type Notice,
  type NotificationSettings,
} from '../api/notifications'
const settings = ref<NotificationSettings | null>(null),
  deviceList = ref<Device[]>([]),
  inbox = ref<Notice[]>([]),
  busy = ref(false),
  message = ref('')
const state = ref<'loading' | 'ready' | 'error' | 'guest'>('loading')
const refreshButton = ref<HTMLButtonElement | null>(null)
const signInLink = ref<HTMLAnchorElement | null>(null)
let loadVersion = 0
const supported =
  'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
const permission = ref(supported ? Notification.permission : 'unsupported')
async function load() {
  if (busy.value) return
  const version = ++loadVersion
  state.value = 'loading'
  message.value = ''
  try {
    await initializeSaved(true)
    if (version !== loadVersion) return
    if (!savedState.ready) {
      state.value = 'error'
      return
    }
    if (!savedState.userId) {
      settings.value = null
      deviceList.value = []
      inbox.value = []
      state.value = 'guest'
      return
    }
    const userId = savedState.userId
    const [nextSettings, nextDevices, nextInbox] = await Promise.all([
      notificationSettings(),
      devices().then((r) => r.results),
      notices().then((r) => r.results),
    ])
    if (version !== loadVersion) return
    if (!savedState.ready || savedState.userId !== userId) {
      state.value = 'error'
      return
    }
    settings.value = nextSettings
    deviceList.value = nextDevices
    inbox.value = nextInbox
    state.value = 'ready'
  } catch {
    if (version === loadVersion) state.value = 'error'
  }
}
async function refresh() {
  if (busy.value || state.value === 'loading') return
  const trigger = document.activeElement
  const pending = load()
  const version = loadVersion
  await pending
  await nextTick()
  if (version !== loadVersion) return
  if (state.value === 'guest' && document.activeElement === document.body && trigger)
    signInLink.value?.focus()
}
function retainActionFocus(event: Event) {
  const trigger = event.currentTarget as HTMLButtonElement
  const row = trigger.closest('li')
  const neighbor =
    row?.nextElementSibling?.querySelector<HTMLButtonElement>('button') ??
    row?.previousElementSibling?.querySelector<HTMLButtonElement>('button')
  return async () => {
    await nextTick()
    if (document.activeElement !== trigger && document.activeElement !== document.body) return
    const target = trigger.isConnected
      ? trigger
      : neighbor?.isConnected
        ? neighbor
        : refreshButton.value
    target?.focus()
  }
}
async function update() {
  if (!settings.value || busy.value || state.value !== 'ready') return
  busy.value = true
  message.value = ''
  try {
    settings.value = await updateNotificationSettings({
      enabled: settings.value.enabled,
      language: settings.value.language,
      default_minutes: settings.value.default_minutes,
    })
    message.value = 'Preferencias guardadas.'
  } catch (e) {
    message.value = String(e)
  } finally {
    busy.value = false
  }
}
async function enable() {
  if (!settings.value?.available || !supported || busy.value || state.value !== 'ready') return
  busy.value = true
  message.value = ''
  try {
    permission.value = await Notification.requestPermission()
    if (permission.value !== 'granted') {
      message.value = 'El navegador no concedió permiso. Puedes cambiarlo en sus ajustes.'
      return
    }
    const registration = await navigator.serviceWorker.register('/sw.js')
    await navigator.serviceWorker.ready
    let subscription = await registration.pushManager.getSubscription()
    if (!subscription) {
      const key = Uint8Array.from(
        atob(settings.value.public_key.replace(/-/g, '+').replace(/_/g, '/')),
        (c) => c.charCodeAt(0),
      )
      subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: key,
      })
    }
    const json = subscription.toJSON()
    const device = await mutateJson<Device>('/me/notifications/subscriptions/', 'POST', {
      endpoint: json.endpoint,
      keys: json.keys,
      consent: true,
      privacy_version: settings.value.privacy_version,
    })
    localStorage.setItem('radar-push-device', device.id)
    settings.value = await updateNotificationSettings({ enabled: true })
    message.value = 'Dispositivo conectado. Usa la prueba para comprobar la recepción.'
    deviceList.value = (await devices()).results
  } catch (e) {
    message.value = e instanceof Error ? e.message : 'No se pudo conectar el dispositivo.'
  } finally {
    busy.value = false
  }
}
async function revoke(id: string, event: Event) {
  if (busy.value || state.value !== 'ready') return
  const restoreFocus = retainActionFocus(event)
  busy.value = true
  message.value = ''
  try {
    let currentDevice: string | null = null
    try {
      currentDevice = localStorage.getItem('radar-push-device')
    } catch {
      // Remote revocation remains available without access to local storage.
    }
    let result = { serverRevoked: true, localCleared: true }
    if (id === currentDevice) result = await disconnectThisDevice(id)
    else await removeDevice(id)
    if (result.serverRevoked)
      deviceList.value = deviceList.value.filter((device) => device.id !== id)
    message.value = result.serverRevoked
      ? result.localCleared
        ? 'Dispositivo revocado en Radar.'
        : 'Radar revocó el dispositivo, pero no pudo completar la limpieza del navegador. Revisa sus ajustes de notificaciones.'
      : result.localCleared
        ? 'Este navegador quedó desconectado, pero Radar no confirmó la revocación. Si el dispositivo sigue en la lista, vuelve a revocarlo.'
        : 'Radar no confirmó la revocación ni pudo completar la limpieza del navegador. Revisa sus ajustes y vuelve a intentar.'
  } catch {
    message.value =
      'Radar no confirmó la revocación. Actualiza los avisos y vuelve a intentar si el dispositivo sigue en la lista.'
  } finally {
    busy.value = false
    await restoreFocus()
  }
}
async function test(id: string) {
  if (busy.value || state.value !== 'ready') return
  busy.value = true
  message.value = ''
  try {
    await mutateJson('/me/notifications/test/', 'POST', { subscription_id: id })
    message.value =
      'Prueba en cola. Puede tardar hasta un minuto; el sistema operativo debe permitir notificaciones.'
  } catch (e) {
    message.value = String(e)
  } finally {
    busy.value = false
  }
}
async function remove(id: string, event: Event) {
  if (busy.value || state.value !== 'ready') return
  const restoreFocus = retainActionFocus(event)
  busy.value = true
  message.value = ''
  try {
    await unsaveEvent(id)
    message.value = 'Evento eliminado de guardados.'
  } catch (e) {
    message.value = String(e)
  } finally {
    busy.value = false
    await restoreFocus()
  }
}
onMounted(load)
onBeforeUnmount(() => loadVersion++)
</script>
<template>
  <section
    id="notificaciones"
    class="flow-panel notification-panel"
    aria-labelledby="notifications-title"
  >
    <h2 id="notifications-title">{{ t('Tus eventos y recordatorios') }}</h2>
    <p>
      {{
        t(
          'Los guardados y avisos son privados. Cada dispositivo necesita tu permiso. Radar no garantiza la entrega si el navegador o sistema la bloquean.',
        )
      }}
    </p>
    <p class="notification-panel__status" role="status">
      {{ state === 'loading' ? t('Cargando recordatorios…') : t(message) }}
    </p>
    <p v-if="state === 'error'" role="alert">
      {{ t('No se pudieron cargar los recordatorios. Reintenta para consultar tus datos.') }}
    </p>
    <p v-else-if="state === 'guest'">
      {{ t('Tu sesión terminó. Vuelve a entrar para consultar tus recordatorios.') }}
      <a ref="signInLink" href="/cuenta/">{{ t('Mi cuenta') }}</a>
    </p>
    <template v-else-if="state === 'ready'">
      <form v-if="settings" class="flow-form" :aria-busy="busy" @submit.prevent="update">
        <label class="notification-toggle"
          ><input v-model="settings.enabled" type="checkbox" :disabled="busy" />{{
            t('Permitir recordatorios de mis eventos')
          }}</label
        >
        <label
          >{{ t('Idioma de notificaciones')
          }}<select
            v-model="settings.language"
            :aria-label="t('Idioma de notificaciones')"
            :disabled="busy"
          >
            <option value="es">{{ t('Español') }}</option>
            <option value="en">{{ t('English') }}</option>
            <option value="fr">{{ t('Français') }}</option>
            <option value="pt">{{ t('Português') }}</option>
          </select></label
        >
        <label
          >{{ t('Anticipación por defecto')
          }}<select
            v-model.number="settings.default_minutes"
            :aria-label="t('Anticipación por defecto')"
            :disabled="busy"
          >
            <option :value="0">{{ t('Al comenzar') }}</option>
            <option :value="15">{{ t('15 minutos antes') }}</option>
            <option :value="60">{{ t('1 hora antes') }}</option>
            <option :value="1440">{{ t('1 día antes') }}</option>
          </select></label
        >
        <button class="flow-button" type="submit" :aria-disabled="busy">
          {{ t('Guardar preferencias') }}
        </button>
      </form>
      <p v-if="!supported">
        {{
          t(
            'Este navegador no ofrece Web Push. En iPhone o iPad instala Radar en la pantalla de inicio y ábrelo desde allí. Puedes seguir usando tus eventos guardados.',
          )
        }}
      </p>
      <p v-else-if="!settings?.available">
        {{ t('El servicio push no está disponible temporalmente.') }}
      </p>
      <button
        v-else
        class="flow-button"
        type="button"
        :disabled="permission === 'denied'"
        :aria-disabled="busy"
        @click="enable"
      >
        {{ t('Permitir notificaciones en este dispositivo') }}
      </button>
      <p v-if="permission === 'denied'">
        {{
          t(
            'El permiso está bloqueado. Cambia los ajustes de notificaciones de este sitio en el navegador.',
          )
        }}
      </p>
      <h3>{{ t('Dispositivos conectados') }}</h3>
      <ul>
        <li v-for="(device, index) in deviceList" :key="device.id">
          {{ t('Dispositivo') }}{{ index + 1 }} ·
          {{ new Date(device.created_at).toLocaleDateString() }}
          <button type="button" :aria-disabled="busy" @click="test(device.id)">
            {{ t('Probar notificación') }}
          </button>
          <button type="button" :aria-disabled="busy" @click="revoke(device.id, $event)">
            {{ t('Revocar') }}
          </button>
        </li>
      </ul>
      <p v-if="!deviceList.length">{{ t('No hay dispositivos conectados.') }}</p>
      <h3>{{ t('Eventos guardados') }}</h3>
      <ul>
        <li v-for="row in Object.values(savedState.events)" :key="row.event.id">
          <a :href="`/eventos/${row.event.slug}/`">{{ row.event.title }}</a> ·
          {{ row.reminder_minutes === null ? 'Sin recordatorio' : `${row.reminder_minutes} min` }}
          <button type="button" :aria-disabled="busy" @click="remove(row.event.id, $event)">
            {{ t('Quitar') }}
          </button>
        </li>
      </ul>
      <p v-if="!Object.keys(savedState.events).length">
        {{ t('Guarda un evento desde su tarjeta o ficha.') }}
      </p>
      <h3>{{ t('Últimos avisos') }}</h3>
      <ul>
        <li v-for="notice in inbox" :key="notice.id">
          <a :href="notice.url">{{ notice.title }}: {{ notice.body }}</a>
        </li>
      </ul>
      <p v-if="!inbox.length">{{ t('Todavía no tienes avisos.') }}</p>
    </template>
    <button
      v-if="state !== 'guest'"
      ref="refreshButton"
      type="button"
      :aria-disabled="state === 'loading' || busy"
      @click="refresh"
    >
      {{ t(state === 'error' ? 'Reintentar' : 'Actualizar avisos') }}
    </button>
  </section>
</template>
<style scoped>
.notification-panel ul {
  padding-inline-start: 1.2rem;
}
.notification-panel li {
  margin-block: 1rem;
  overflow-wrap: anywhere;
}
.notification-panel__status:empty {
  margin: 0;
}
.flow-form .notification-toggle {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-height: 44px;
}
.flow-form .notification-toggle input[type='checkbox'] {
  flex: 0 0 1.25rem;
  width: 1.25rem;
  height: 1.25rem;
  min-height: 1.25rem;
  margin: 0;
  padding: 0;
  accent-color: var(--accent-ink);
}
button[aria-disabled='true'] {
  cursor: wait;
  opacity: 0.6;
  transform: none;
  transition: none;
}
button {
  min-height: 44px;
  font: inherit;
}
select {
  font: inherit;
  max-width: 100%;
}
</style>
