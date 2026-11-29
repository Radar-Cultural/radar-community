<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { listCategories, type CulturalCategory } from '../api/radar'
import {
  deletePreferences,
  ownPreferences,
  savePreferences,
  type Preferences,
} from '../api/discovery'
import RequestLoader from './RequestLoader.vue'

const categories = ref<CulturalCategory[]>([])
const preferences = ref<Preferences>({
  enabled: false,
  category_ids: [],
  place_ids: [],
  attendance_modes: [],
  languages: [],
})
const loading = ref(true)
const saving = ref(false)
const message = ref('')
const error = ref('')
async function load() {
  loading.value = true
  error.value = ''
  try {
    const [data, catalog] = await Promise.all([ownPreferences(), listCategories()])
    preferences.value = data
    categories.value = catalog.results
  } catch {
    error.value = 'No pudimos cargar tus gustos. Puedes volver a intentarlo.'
  } finally {
    loading.value = false
  }
}
async function save() {
  saving.value = true
  error.value = ''
  message.value = ''
  try {
    preferences.value = await savePreferences(preferences.value)
    message.value =
      'Tus gustos se guardaron. La próxima selección de la agenda los tendrá en cuenta.'
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'No pudimos guardar tus gustos.'
  } finally {
    saving.value = false
  }
}
async function clear() {
  saving.value = true
  error.value = ''
  try {
    await deletePreferences()
    preferences.value = {
      enabled: false,
      category_ids: [],
      place_ids: [],
      attendance_modes: [],
      languages: [],
    }
    message.value = 'Tus gustos y recorridos personalizados se borraron.'
  } catch {
    error.value = 'No pudimos borrar tus gustos. Inténtalo de nuevo.'
  } finally {
    saving.value = false
  }
}
onMounted(() => void load())
</script>
<template>
  <section id="gustos" class="preferences" aria-labelledby="preferences-title">
    <p class="flow-kicker">Descubrir a tu manera</p>
    <h2 id="preferences-title">Qué te mueve</h2>
    <p>Elige lo que te interesa. Solo usamos los gustos que tú declaras; no seguimos tus clics.</p>
    <RequestLoader v-if="loading" text="Cargando tus gustos…" />
    <form v-else @submit.prevent="save">
      <label class="preferences__check"
        ><input v-model="preferences.enabled" type="checkbox" />Usar mis gustos para descubrir
        eventos</label
      >
      <fieldset>
        <legend>Disciplinas · hasta ocho</legend>
        <div class="preferences__options">
          <label v-for="category in categories" :key="category.id" class="preferences__check"
            ><input
              v-model="preferences.category_ids"
              type="checkbox"
              :value="category.id"
              :disabled="
                preferences.category_ids.length >= 8 &&
                !preferences.category_ids.includes(category.id)
              "
            />{{ category.name }}</label
          >
        </div>
      </fieldset>
      <fieldset>
        <legend>Cómo te gusta participar</legend>
        <div class="preferences__options">
          <label class="preferences__check"
            ><input
              v-model="preferences.attendance_modes"
              type="checkbox"
              value="OfflineEventAttendanceMode"
            />Presencial</label
          ><label class="preferences__check"
            ><input
              v-model="preferences.attendance_modes"
              type="checkbox"
              value="OnlineEventAttendanceMode"
            />En línea</label
          ><label class="preferences__check"
            ><input
              v-model="preferences.attendance_modes"
              type="checkbox"
              value="MixedEventAttendanceMode"
            />Híbrido</label
          >
        </div>
      </fieldset>
      <div class="flow-actions">
        <button class="flow-button" :disabled="saving" type="submit">
          {{ saving ? 'Guardando…' : 'Guardar mis gustos' }}
        </button>
        <button
          type="button"
          class="flow-button flow-button--quiet"
          :disabled="saving"
          @click="clear"
        >
          Borrar mis gustos
        </button>
      </div>
      <a href="/agenda/">Volver a descubrir eventos ↗</a>
    </form>
    <p role="status">{{ message }}</p>
    <p v-if="error" class="flow-error" role="alert">
      {{ error }} <button v-if="!loading" type="button" @click="load">Reintentar</button>
    </p>
  </section>
</template>
<style scoped>
.preferences {
  margin-top: 2rem;
  padding-top: 2rem;
  border-top: 1px solid var(--line);
  scroll-margin-top: 7rem;
}
.preferences h2 {
  font: 600 1.7rem var(--display);
  margin: 0.5rem 0;
}
.preferences > p {
  color: var(--text-soft);
  line-height: 1.6;
}
.preferences form {
  display: grid;
  gap: 1.5rem;
}
.preferences fieldset {
  margin: 0;
  border: 1px solid var(--line);
  border-radius: 1rem;
  padding: 1rem;
  min-width: 0;
}
.preferences legend {
  font-size: 0.85rem;
  padding: 0 0.5rem;
  font-weight: 700;
}
.preferences__options {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.preferences__check {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.65rem;
  border-radius: 0.7rem;
  background: var(--canvas);
  color: var(--text);
  font-size: 0.85rem;
  line-height: 1.4;
}
.preferences input {
  width: 1.1rem;
  height: 1.1rem;
  accent-color: var(--accent-ink);
  flex: none;
}
</style>
