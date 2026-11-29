<script setup lang="ts">
import { t } from '../i18n'
import { ref } from 'vue'
import {
  accessibility,
  applyAccessibility,
  resetAccessibility,
} from '../composables/useAccessibility'
const dialog = ref<HTMLDialogElement | null>(null),
  trigger = ref<HTMLButtonElement | null>(null)
function open() {
  dialog.value?.showModal()
  const select = dialog.value?.querySelector<HTMLSelectElement>('select[name="language"]')
  if (select) select.value = document.documentElement.lang.split('-')[0] || 'es'
}
function close() {
  dialog.value?.close()
  trigger.value?.focus()
}
defineExpose({ open })
</script>
<template>
  <button
    ref="trigger"
    type="button"
    class="display-trigger"
    aria-haspopup="dialog"
    :aria-label="t('Idioma y accesibilidad')"
    @click="open"
  >
    <span aria-hidden="true">{{ t('Aa') }}</span>
  </button>
  <dialog
    ref="dialog"
    class="display-dialog"
    aria-labelledby="display-preferences-title"
    @cancel.prevent="close"
  >
    <h2 id="display-preferences-title">{{ t('Idioma y accesibilidad') }}</h2>
    <label
      >{{ t('Idioma de la interfaz')
      }}<select id="radar-language" name="language" :aria-label="t('Idioma de la interfaz')">
        <option value="es">{{ t('Español') }}</option>
        <option value="en">{{ t('English') }}</option>
        <option value="fr">{{ t('Français') }}</option>
        <option value="pt">{{ t('Português') }}</option>
      </select></label
    >
    <label
      >{{ t('Tamaño del texto')
      }}<select
        v-model="accessibility.text"
        :aria-label="t('Tamaño del texto')"
        @change="applyAccessibility"
      >
        <option value="normal">{{ t('Normal') }}</option>
        <option value="large">{{ t('Grande') }}</option>
        <option value="larger">{{ t('Muy grande') }}</option>
      </select></label
    >
    <label
      ><input v-model="accessibility.contrast" type="checkbox" @change="applyAccessibility" />{{
        t('Contraste reforzado')
      }}</label
    >
    <label
      ><input v-model="accessibility.motion" type="checkbox" @change="applyAccessibility" />{{
        t('Reducir movimiento')
      }}</label
    >
    <label
      ><input v-model="accessibility.links" type="checkbox" @change="applyAccessibility" />{{
        t('Subrayar enlaces')
      }}</label
    >
    <p>
      {{
        t(
          'Estas preferencias se guardan sólo en este navegador. Los títulos y textos de los eventos conservan su idioma original.',
        )
      }}
    </p>
    <button type="button" @click="resetAccessibility">{{ t('Restablecer accesibilidad') }}</button
    ><button type="button" @click="close">{{ t('Cerrar') }}</button>
  </dialog>
</template>
<style scoped>
.display-trigger {
  width: 44px;
  min-height: 44px;
  border: 1px solid var(--line-strong);
  border-radius: 0.8rem;
  color: var(--text);
  background: var(--surface);
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.display-dialog {
  position: fixed;
  inset: 0;
  margin: auto;
  width: min(32rem, calc(100% - 2rem));
  max-height: 85dvh;
  overflow: auto;
  padding: 1.5rem;
  border: 2px solid var(--line-strong);
  border-radius: 1.2rem;
  background: var(--surface, #fff);
  color: var(--text, #171c1b);
  box-shadow: var(--shadow);
}
.display-dialog::backdrop {
  background: rgb(0 0 0/0.55);
}
label {
  display: block;
  margin-block: 1rem;
}
select {
  display: block;
  max-width: 100%;
  min-height: 44px;
  font: inherit;
  background: var(--surface, #fff);
  color: inherit;
  border: 1px solid currentColor;
  border-radius: 0.4rem;
  padding: 0.4rem;
}
input {
  width: 1.2rem;
  height: 1.2rem;
  vertical-align: middle;
}
button {
  min-height: 44px;
  padding: 0.5rem;
  font: inherit;
  cursor: pointer;
}
p {
  line-height: 1.6;
}
</style>
