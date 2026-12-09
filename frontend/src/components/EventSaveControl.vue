<script setup lang="ts">
import { t } from '../i18n'
import { computed, nextTick, onMounted, ref } from 'vue'
import { initializeSaved, savedState, saveEvent, unsaveEvent } from '../api/notifications'
const props = defineProps<{ eventId: string }>()
const control = ref<HTMLElement | null>(null)
const busy = ref(false),
  loading = ref(!savedState.ready),
  loadFailed = ref(false),
  error = ref(''),
  minutes = ref<number | null>(null)
const saved = computed(() => savedState.events[props.eventId])
onMounted(() => {
  if (!savedState.ready) void loadSaved()
})
async function loadSaved() {
  loading.value = true
  loadFailed.value = false
  error.value = ''
  try {
    await initializeSaved()
  } catch {
    loadFailed.value = true
    error.value = 'No se pudieron consultar tus eventos guardados.'
  } finally {
    loading.value = false
  }
}
async function retrySaved() {
  await loadSaved()
  await nextTick()
  control.value?.querySelector<HTMLElement>('button:not([disabled]), summary, a[href]')?.focus()
}
async function save() {
  busy.value = true
  error.value = ''
  try {
    await saveEvent(props.eventId, minutes.value)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'No se pudo guardar.'
  } finally {
    busy.value = false
  }
}
async function remove() {
  busy.value = true
  error.value = ''
  try {
    await unsaveEvent(props.eventId)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'No se pudo eliminar.'
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <div ref="control" class="event-save" data-event-save>
    <p v-if="loading" role="status">{{ t('Cargando…') }}</p>
    <button v-else-if="loadFailed" type="button" @click="retrySaved">
      {{ t('Reintentar') }}
    </button>
    <a v-else-if="savedState.ready && !savedState.userId" href="/cuenta/"
      >{{ t('Entra para guardar y recordar este evento ↗') }}
    </a>
    <details
      v-else-if="savedState.userId"
      @toggle="minutes = saved ? saved.reminder_minutes : savedState.defaultMinutes"
    >
      <summary>{{ t(saved ? 'Evento guardado' : 'Guardar evento y recordatorio') }}</summary>
      <form @submit.prevent="save">
        <label
          >{{ t('Recordatorio') }}
          <select v-model="minutes" :aria-label="t('Recordatorio')" :disabled="busy">
            <option :value="null">{{ t('Sin recordatorio') }}</option>
            <option :value="0">{{ t('Al comenzar') }}</option>
            <option :value="15">{{ t('15 minutos antes') }}</option>
            <option :value="60">{{ t('1 hora antes') }}</option>
            <option :value="1440">{{ t('1 día antes') }}</option>
          </select>
        </label>
        <p v-if="saved">
          {{ t('Anticipación guardada:') }}
          {{
            saved.reminder_minutes === null ? 'sin recordatorio' : `${saved.reminder_minutes} min`
          }}
        </p>
        <p>
          {{ t('Activa el permiso y configura tus dispositivos en') }}
          <a href="/cuenta/#notificaciones">{{ t('Mi cuenta') }} </a>.
        </p>
        <button type="submit" :disabled="busy">{{ t(busy ? 'Guardando…' : 'Guardar') }}</button>
        <button v-if="saved" type="button" :disabled="busy" @click="remove">
          {{ t('Quitar de guardados') }}
        </button>
      </form>
    </details>
    <p role="status">{{ t(error) }}</p>
  </div>
</template>
<style scoped>
.event-save {
  margin-block: 1rem;
  font-size: 0.9rem;
}
summary,
button,
select {
  min-height: 44px;
  cursor: pointer;
}
form {
  display: grid;
  gap: 0.6rem;
  padding-block: 0.8rem;
}
label {
  display: grid;
  gap: 0.4rem;
}
button,
select {
  background: var(--surface, #fff);
  color: var(--text, #171c1b);
  border: 1px solid currentColor;
  border-radius: 0.6rem;
  padding: 0.5rem;
  font: inherit;
}
p:empty {
  display: none;
}
</style>
