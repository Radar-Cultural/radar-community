<script setup lang="ts">
import { nextTick, onMounted, ref, watch } from 'vue'
import { t } from '../i18n'
import { confirmPasswordReset, requestPasswordReset } from '../api/accountSecurity'
const props = defineProps<{
  token?: string
  enabled: boolean
  mailEnabled: boolean
  initialEmail?: string
  contactEmail?: string
}>()
const emit = defineEmits<{ cancel: []; changed: [] }>()
const email = ref(props.initialEmail || ''),
  password = ref(''),
  confirmation = ref('')
const saving = ref(false),
  error = ref(''),
  notice = ref(''),
  visible = ref(false)
const title = ref<HTMLElement | null>(null)
async function submit() {
  if (!props.enabled || (!props.token && !props.mailEnabled)) return
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    if (props.token) {
      if (password.value !== confirmation.value) {
        error.value = t('Las contraseñas deben coincidir.')
        return
      }
      await confirmPasswordReset(props.token, password.value, confirmation.value)
      password.value = ''
      confirmation.value = ''
      emit('changed')
    } else {
      await requestPasswordReset(email.value.trim())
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
onMounted(() => title.value?.focus())
watch(
  () => props.token,
  async () => {
    password.value = ''
    confirmation.value = ''
    error.value = ''
    notice.value = ''
    visible.value = false
    await nextTick()
    title.value?.focus()
  },
)
</script>
<template>
  <section
    id="recuperar"
    class="page-width flow-layout account-recovery"
    aria-labelledby="recovery-title"
  >
    <div class="flow-intro">
      <p class="flow-kicker">{{ t('Seguridad de tu cuenta') }}</p>
      <h1 id="recovery-title" ref="title" tabindex="-1">
        {{ t(token ? 'Elige una contraseña nueva' : 'Recupera tu acceso') }}
      </h1>
      <p>
        {{
          t(
            'Solicitar un enlace no cambia la contraseña ni cierra tus sesiones. Tú confirmas el cambio.',
          )
        }}
      </p>
      <button type="button" :disabled="saving" @click="emit('cancel')">
        {{ t('Volver a mi cuenta') }}
      </button>
    </div>
    <div class="flow-panel">
      <p v-if="!enabled || (!token && !mailEnabled)" class="flow-note" role="status">
        {{
          t(
            'El correo de seguridad aún no está disponible en esta instancia. Puedes seguir usando tu contraseña actual.',
          )
        }}
      </p>
      <p v-if="contactEmail && (!enabled || (!token && !mailEnabled))">
        {{ t('Contacto para recuperar el acceso:') }}
        <a :href="`mailto:${contactEmail}`">{{ contactEmail }}</a>
      </p>
      <form class="flow-form" :aria-busy="saving" @submit.prevent="submit">
        <template v-if="token">
          <p class="flow-note">
            {{
              t(
                'El enlace sólo se conserva en esta pantalla. Al confirmar se cerrarán las sesiones anteriores y se revocarán tus dispositivos push. Tus gustos, guardados y equipos se conservan.',
              )
            }}
          </p>
          <label for="recovery-password"
            >{{ t('Contraseña nueva')
            }}<input
              id="recovery-password"
              v-model="password"
              :type="visible ? 'text' : 'password'"
              autocomplete="new-password"
              minlength="8"
              maxlength="4096"
              required
          /></label>
          <label for="recovery-confirmation"
            >{{ t('Repite la contraseña nueva')
            }}<input
              id="recovery-confirmation"
              v-model="confirmation"
              :type="visible ? 'text' : 'password'"
              autocomplete="new-password"
              minlength="8"
              maxlength="4096"
              required
          /></label>
          <button
            class="flow-button flow-button--quiet"
            type="button"
            :aria-pressed="visible"
            @click="visible = !visible"
          >
            {{ t(visible ? 'Ocultar contraseñas' : 'Mostrar contraseñas') }}
          </button>
          <p class="flow-note">
            {{
              t(
                'Usa al menos ocho caracteres y una contraseña que no sea común ni se parezca a tus datos personales.',
              )
            }}
          </p>
        </template>
        <label v-else for="recovery-email"
          >{{ t('Correo de tu cuenta')
          }}<input
            id="recovery-email"
            v-model.trim="email"
            type="email"
            autocomplete="email"
            maxlength="254"
            required
        /></label>
        <button
          class="flow-button"
          type="submit"
          :disabled="saving || !enabled || (!token && !mailEnabled)"
        >
          {{ t(token ? 'Confirmar contraseña nueva' : 'Solicitar enlace de recuperación') }}
        </button>
      </form>
      <p v-if="error" class="flow-error" role="alert">{{ error }}</p>
      <p v-if="notice" class="flow-status" role="status">{{ notice }}</p>
    </div>
  </section>
</template>
<style scoped>
.account-recovery {
  padding-block: 1.5rem 4rem;
}
button {
  min-height: 44px;
}
.flow-intro button {
  margin-top: 1.2rem;
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--line-strong);
  border-radius: 0.7rem;
  padding: 0.8rem 1rem;
}
</style>
