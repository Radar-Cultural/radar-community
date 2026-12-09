<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import { t } from '../i18n'
import { confirmEmailVerification, requestEmailVerification } from '../api/accountSecurity'
const props = defineProps<{
  verified: boolean
  token?: string
  enabled: boolean
  mailEnabled: boolean
}>()
const emit = defineEmits<{ verified: []; signOut: []; discard: []; recover: [] }>()
const saving = ref(false),
  error = ref(''),
  notice = ref('')
const heading = ref<HTMLElement | null>(null)
async function submit() {
  if (!props.enabled || (!props.token && !props.mailEnabled)) return
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    if (props.token) {
      await confirmEmailVerification(props.token)
      emit('verified')
    } else {
      await requestEmailVerification()
      notice.value = t(
        'Solicitud recibida. Si procede, se preparará un correo; revisa tu buzón. No se confirma su recepción.',
      )
    }
  } catch (cause) {
    error.value =
      cause instanceof Error ? t(cause.message) : t('No se pudo completar. Vuelve a intentar.')
  } finally {
    saving.value = false
  }
}
watch(
  () => props.token,
  async () => {
    error.value = ''
    notice.value = ''
    if (props.token) {
      await nextTick()
      heading.value?.focus()
    }
  },
)
onMounted(() => {
  if (props.token) heading.value?.focus()
})
</script>
<template>
  <section class="email-security" aria-labelledby="email-security-title">
    <h2 id="email-security-title" ref="heading" tabindex="-1">{{ t('Correo y acceso') }}</h2>
    <p v-if="verified">{{ t('Correo verificado para esta cuenta.') }}</p>
    <p v-else class="flow-note">
      {{
        t(
          enabled
            ? 'Tu correo todavía no está verificado. Verificarlo demuestra que controlas ese buzón.'
            : 'Correo de acceso declarado. La verificación todavía no está disponible; tus funciones actuales se conservan.',
        )
      }}
    </p>
    <p v-if="token" class="flow-note">
      {{
        t(
          'Este enlace sólo confirma el correo de la cuenta que lo solicitó. Usa esa cuenta y confirma explícitamente.',
        )
      }}
    </p>
    <div class="email-security__actions">
      <button
        v-if="!verified || token"
        type="button"
        :disabled="saving || !enabled || (!token && !mailEnabled)"
        @click="submit"
      >
        {{ t(token ? 'Confirmar mi correo' : 'Solicitar verificación') }}
      </button>
      <button v-if="token" type="button" :disabled="saving" @click="emit('signOut')">
        {{ t('Usar otra cuenta') }}
      </button>
      <button v-if="token" type="button" :disabled="saving" @click="emit('discard')">
        {{ t('Descartar este enlace') }}
      </button>
      <button type="button" :disabled="saving" @click="emit('recover')">
        {{ t('Recuperar contraseña') }}
      </button>
    </div>
    <p v-if="enabled && !mailEnabled && !token" class="flow-note">
      {{
        t(
          'El envío de correo está temporalmente desactivado. Un enlace ya recibido se puede confirmar si sigue vigente.',
        )
      }}
    </p>
    <p v-if="error" class="flow-error" role="alert">{{ error }}</p>
    <p v-if="notice" class="flow-status" role="status">{{ notice }}</p>
  </section>
</template>
<style scoped>
h2 {
  font: 600 1.05rem/1.4 var(--display);
}
.email-security__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.7rem;
}
button {
  min-height: 44px;
  padding: 0.7rem 0.85rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.7rem;
  background: var(--surface);
  color: var(--text);
}
</style>
