<script setup lang="ts">
import { t } from '../i18n'
import { onUnmounted, ref, watch, nextTick, useId } from 'vue'
const props = defineProps<{
  open: boolean
  title: string
  description: string
  action: string
  busy?: boolean
}>()
const emit = defineEmits<{ confirm: []; cancel: [] }>()
const dialog = ref<HTMLDialogElement | null>(null)
const titleId = useId(),
  descriptionId = useId()
let previous: HTMLElement | null = null
watch(
  () => props.open,
  async (open) => {
    await nextTick()
    if (open) {
      previous = document.activeElement as HTMLElement
      dialog.value?.showModal()
    } else {
      dialog.value?.close()
      previous?.focus()
    }
  },
  { immediate: true },
)
onUnmounted(() => dialog.value?.close())
</script>
<template>
  <dialog
    ref="dialog"
    :aria-labelledby="titleId"
    :aria-describedby="descriptionId"
    @cancel.prevent="emit('cancel')"
  >
    <h2 :id="titleId">{{ title }}</h2>
    <p :id="descriptionId">{{ description }}</p>
    <slot />
    <div>
      <button autofocus type="button" :disabled="busy" @click="emit('cancel')">
        {{ t('Cancelar') }}</button
      ><button class="flow-button" type="button" :disabled="busy" @click="emit('confirm')">
        {{ busy ? t('Guardando…') : action }}
      </button>
    </div>
  </dialog>
</template>
<style scoped>
dialog {
  width: min(calc(100% - 2rem), 34rem);
  border: 1px solid var(--line-strong);
  border-radius: 1.5rem;
  padding: 2rem;
  color: var(--text);
  background: var(--surface);
  box-shadow: var(--shadow);
}
dialog::backdrop {
  background: rgb(11 10 15/0.65);
}
h2 {
  font: 600 1.5rem/1.3 var(--display);
  letter-spacing: -0.03em;
  margin: 0 0 1rem;
}
p {
  line-height: 1.7;
  color: var(--text-soft);
}
dialog > div {
  display: flex;
  gap: 0.8rem;
  justify-content: flex-end;
  flex-wrap: wrap;
  margin-top: 2rem;
}
button {
  min-height: 44px;
  padding: 0.7rem 1rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.8rem;
  background: var(--canvas);
  color: var(--text);
}
</style>
