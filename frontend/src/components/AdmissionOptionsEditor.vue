<script setup lang="ts">
import { nextTick, ref, toRaw, watch } from 'vue'
import { t } from '../i18n'
import type { AdmissionOption } from '../api/radar'
import { emptyAdmissionEntry, type AdmissionEntry } from './admissionOptions'

const MAX_OPTIONS = 20
type Availability = NonNullable<AdmissionOption['availability']>
const props = defineProps<{ entries: AdmissionEntry[]; disabled: boolean }>()
const emit = defineEmits<{ 'update:entries': [entries: AdmissionEntry[]] }>()
const root = ref<HTMLElement | null>(null)
const openByKey = ref<Record<string, boolean>>({})
const removed = ref<{ entry: AdmissionEntry; index: number } | null>(null)
let lastEmitted: AdmissionEntry[] | null = null

watch(
  () => props.entries,
  (entries) => {
    if (lastEmitted !== toRaw(entries)) removed.value = null
    lastEmitted = null
    const open: Record<string, boolean> = {}
    for (const entry of entries) {
      open[entry.key] =
        openByKey.value[entry.key] ?? Boolean(entry.option.url || entry.option.availability)
    }
    openByKey.value = open
  },
  { immediate: true },
)

function change(entries: AdmissionEntry[]) {
  lastEmitted = entries
  emit('update:entries', entries)
}

function inputValue(event: Event): string {
  return (event.target as HTMLInputElement | HTMLSelectElement).value
}

function update(index: number, patch: Partial<AdmissionOption>) {
  change(
    props.entries.map((entry, position) =>
      position === index ? { ...entry, option: { ...entry.option, ...patch } } : entry,
    ),
  )
}

function updateAvailability(index: number, event: Event) {
  const value = inputValue(event)
  change(
    props.entries.map((entry, position) => {
      if (position !== index) return entry
      const option = { ...entry.option }
      delete option.availability
      return {
        ...entry,
        option: { ...option, ...(value ? { availability: value as Availability } : {}) },
      }
    }),
  )
}

function advancedToggle(key: string, event: Event) {
  openByKey.value = {
    ...openByKey.value,
    [key]: (event.target as HTMLDetailsElement).open,
  }
}

function focusName(key: string) {
  root.value?.querySelector<HTMLInputElement>(`#${key}-name`)?.focus()
}

async function add() {
  if (props.disabled || props.entries.length >= MAX_OPTIONS) return
  const entry = emptyAdmissionEntry()
  change([...props.entries, entry])
  await nextTick()
  focusName(entry.key)
}

async function remove(index: number) {
  if (props.disabled || props.entries.length <= 1) return
  const entry = props.entries[index]
  if (!entry) return
  removed.value = { entry, index }
  change(props.entries.filter((_entry, position) => position !== index))
  await nextTick()
  root.value?.querySelector<HTMLButtonElement>('[data-admission-undo]')?.focus()
}

async function undo() {
  if (props.disabled || !removed.value || props.entries.length >= MAX_OPTIONS) return
  const { entry, index } = removed.value
  removed.value = null
  const entries = [...props.entries]
  entries.splice(index, 0, entry)
  change(entries)
  await nextTick()
  focusName(entry.key)
}
</script>

<template>
  <div ref="root" class="admission-editor">
    <div v-for="(entry, index) in entries" :key="entry.key" class="admission-editor__entry">
      <div class="admission-editor__heading">
        <strong
          >{{ t('Tarifas') }} <span>{{ index + 1 }} / {{ entries.length }}</span></strong
        >
        <button
          v-if="entries.length > 1"
          type="button"
          class="admission-editor__action"
          :aria-label="`${t('Quitar tarifa')} ${index + 1}`"
          :disabled="disabled"
          @click="remove(index)"
        >
          {{ t('Quitar tarifa') }}
        </button>
      </div>
      <div class="admission-editor__primary">
        <label :for="`${entry.key}-name`">
          {{ t('Nombre de la tarifa') }}
          <input
            :id="`${entry.key}-name`"
            :value="entry.option.name"
            type="text"
            maxlength="160"
            required
            :disabled="disabled"
            @input="update(index, { name: inputValue($event) })"
          />
        </label>
        <label :for="`${entry.key}-price`">
          {{ t('Precio') }}
          <input
            :id="`${entry.key}-price`"
            :value="entry.option.price"
            type="text"
            inputmode="decimal"
            maxlength="64"
            required
            :disabled="disabled"
            @input="update(index, { price: inputValue($event) })"
          />
        </label>
        <label :for="`${entry.key}-currency`">
          {{ t('Moneda ISO') }}
          <input
            :id="`${entry.key}-currency`"
            :value="entry.option.price_currency"
            type="text"
            maxlength="3"
            pattern="[A-Za-z]{3}"
            autocomplete="off"
            autocapitalize="characters"
            :spellcheck="false"
            required
            :disabled="disabled"
            @input="update(index, { price_currency: inputValue($event) })"
          />
        </label>
      </div>
      <details
        class="admission-editor__advanced"
        :open="openByKey[entry.key]"
        @toggle="advancedToggle(entry.key, $event)"
      >
        <summary>{{ t('Detalles de la tarifa') }}</summary>
        <div class="admission-editor__advanced-fields">
          <label :for="`${entry.key}-url`">
            {{ t('Enlace de compra o reserva (opcional)') }}
            <input
              :id="`${entry.key}-url`"
              :value="entry.option.url || ''"
              type="url"
              :disabled="disabled"
              @input="update(index, { url: inputValue($event) })"
            />
          </label>
          <label :for="`${entry.key}-availability`">
            {{ t('Disponibilidad (opcional)') }}
            <select
              :id="`${entry.key}-availability`"
              :value="entry.option.availability || ''"
              :disabled="disabled"
              @change="updateAvailability(index, $event)"
            >
              <option value="">{{ t('Sin especificar') }}</option>
              <option value="InStock">{{ t('Disponible') }}</option>
              <option value="SoldOut">{{ t('Agotado') }}</option>
              <option value="PreOrder">{{ t('Reserva anticipada') }}</option>
              <option value="LimitedAvailability">{{ t('Disponibilidad limitada') }}</option>
              <option value="OnlineOnly">{{ t('Sólo en línea') }}</option>
              <option value="OfflineOnly">{{ t('Sólo presencial') }}</option>
            </select>
          </label>
        </div>
      </details>
    </div>
    <div class="admission-editor__actions">
      <button
        type="button"
        class="admission-editor__action"
        :disabled="disabled || entries.length >= MAX_OPTIONS"
        @click="add"
      >
        {{ t('Añadir tarifa') }}
      </button>
      <div v-if="removed" class="admission-editor__undo" role="status">
        <span>{{ t('Tarifa eliminada.') }}</span>
        <button
          type="button"
          class="admission-editor__action"
          data-admission-undo
          :disabled="disabled || entries.length >= MAX_OPTIONS"
          @click="undo"
        >
          {{ t('Deshacer eliminación') }}
        </button>
      </div>
    </div>
    <p v-if="entries.length >= MAX_OPTIONS" class="flow-note" role="status">
      {{ t('Máximo 20 tarifas por evento.') }}
    </p>
  </div>
</template>

<style scoped>
.admission-editor {
  display: grid;
  gap: 1rem;
  min-width: 0;
}
.admission-editor__entry {
  display: grid;
  gap: 0.85rem;
  min-width: 0;
  padding: 1rem;
  border: 1px solid var(--line);
  border-radius: 0.75rem;
  background: var(--canvas);
}
.admission-editor__heading,
.admission-editor__actions,
.admission-editor__undo {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.7rem;
}
.admission-editor__heading {
  justify-content: space-between;
}
.admission-editor__heading strong {
  font-size: 0.95rem;
}
.admission-editor__heading span {
  color: var(--text-soft);
  font-weight: 500;
}
.admission-editor__primary {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr) minmax(0, 0.85fr);
  gap: 0.75rem;
}
.admission-editor label {
  min-width: 0;
}
.admission-editor__action,
.admission-editor__advanced summary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 2.75rem;
  padding: 0.55rem 0.8rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.55rem;
  background: var(--surface);
  color: var(--text);
  font: 700 0.9rem var(--body);
  cursor: pointer;
}
.admission-editor__action:disabled {
  opacity: 0.55;
  cursor: wait;
}
.admission-editor__action:focus-visible,
.admission-editor__advanced summary:focus-visible {
  outline: 3px solid var(--focus-ring);
  outline-offset: 2px;
}
.admission-editor__advanced summary {
  width: fit-content;
  max-width: 100%;
  list-style-position: inside;
}
.admission-editor__advanced-fields {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
  gap: 0.75rem;
  margin-top: 0.75rem;
}
@media (max-width: 620px) {
  .admission-editor__primary,
  .admission-editor__advanced-fields {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
