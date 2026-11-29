<script setup lang="ts">
import { t } from '../i18n'
import { onMounted, ref } from 'vue'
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
const supported =
  'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
const permission = ref(supported ? Notification.permission : 'unsupported')
async function load() {
  try {
    await initializeSaved(true)
    ;[settings.value, deviceList.value, inbox.value] = await Promise.all([
      notificationSettings(),
      devices().then((r) => r.results),
      notices().then((r) => r.results),
    ])
  } catch (e) {
    message.value = e instanceof Error ? e.message : 'No se pudieron cargar los recordatorios.'
  }
}
async function update() {
  if (!settings.value) return
  busy.value = true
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
  if (!settings.value?.available || !supported) return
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
async function revoke(id: string) {
  busy.value = true
  try {
    if (id === localStorage.getItem('radar-push-device')) await disconnectThisDevice()
    else await removeDevice(id)
    deviceList.value = (await devices()).results
    message.value = 'Dispositivo revocado.'
  } catch (e) {
    message.value = String(e)
  } finally {
    busy.value = false
  }
}
async function test(id: string) {
  busy.value = true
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
async function remove(id: string) {
  try {
    await unsaveEvent(id)
    message.value = 'Evento eliminado de guardados.'
  } catch (e) {
    message.value = String(e)
  }
}
onMounted(load)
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
    <form v-if="settings" class="flow-form" @submit.prevent="update">
      <label
        ><input v-model="settings.enabled" type="checkbox" />{{
          t('Permitir recordatorios de mis eventos')
        }}</label
      >
      <label
        >{{ t('Idioma de notificaciones')
        }}<select v-model="settings.language" :aria-label="t('Idioma de notificaciones')">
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
        >
          <option :value="0">{{ t('Al comenzar') }}</option>
          <option :value="15">{{ t('15 minutos antes') }}</option>
          <option :value="60">{{ t('1 hora antes') }}</option>
          <option :value="1440">{{ t('1 día antes') }}</option>
        </select></label
      >
      <button class="flow-button" type="submit" :disabled="busy">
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
      :disabled="busy || permission === 'denied'"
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
    <p role="status">{{ t(message) }}</p>
    <h3>{{ t('Dispositivos conectados') }}</h3>
    <ul>
      <li v-for="(device, index) in deviceList" :key="device.id">
        {{ t('Dispositivo') }}{{ index + 1 }} ·
        {{ new Date(device.created_at).toLocaleDateString() }}
        <button type="button" :disabled="busy" @click="test(device.id)">
          {{ t('Probar notificación') }}
        </button>
        <button type="button" :disabled="busy" @click="revoke(device.id)">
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
        <button type="button" @click="remove(row.event.id)">{{ t('Quitar') }}</button>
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
    <button type="button" @click="load">{{ t('Actualizar avisos') }}</button>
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
button {
  min-height: 44px;
  font: inherit;
}
select {
  font: inherit;
  max-width: 100%;
}
</style>
