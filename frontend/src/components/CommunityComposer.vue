<script setup lang="ts">
import { t } from '../i18n'
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import { repositoryUrl } from '../api/github'
import { createProposal } from '../api/proposals'
import NativeProposalBoard from './NativeProposalBoard.vue'
const props = defineProps<{
  kind: 'suggestion' | 'proposal'
  nativeAvailable?: boolean
  nativeEnabled?: boolean
  signedIn?: boolean
  userId?: string | null
}>()
const emit = defineEmits<{ identityObserved: [userId: string] }>()
const savingNative = ref(false),
  nativeError = ref(''),
  nativeNotice = ref(''),
  nativeRevision = ref(0)
const title = ref(''),
  problem = ref(''),
  proposal = ref(''),
  alternatives = ref(''),
  prepared = ref(false),
  copied = ref(false),
  copyError = ref(false)
const reviewHeading = ref<HTMLHeadingElement | null>(null)
let context = 0
let alive = true
function clearAuthenticatedDraft() {
  context++
  savingNative.value = false
  nativeNotice.value = ''
  nativeError.value = ''
  title.value = ''
  problem.value = ''
  proposal.value = ''
  alternatives.value = ''
  prepared.value = false
}
function identityObserved(userId: string) {
  if (props.userId === userId) return
  clearAuthenticatedDraft()
  emit('identityObserved', userId)
}
watch(
  () => [props.signedIn, props.userId] as const,
  (value, previous) => {
    if (!previous || (value[0] === previous[0] && value[1] === previous[1])) return
    if (previous[0] && (!value[0] || value[1] !== previous[1])) {
      clearAuthenticatedDraft()
    } else {
      context++
      savingNative.value = false
      nativeNotice.value = ''
      nativeError.value = ''
    }
  },
  { flush: 'sync' },
)
watch(
  () => props.nativeEnabled,
  (enabled) => {
    if (!enabled) {
      context++
      savingNative.value = false
    }
  },
  { flush: 'sync' },
)
onUnmounted(() => {
  alive = false
  context++
})
const prefix = computed(() => t(props.kind === 'suggestion' ? 'Sugerencia' : 'Propuesta'))
const fullTitle = computed(() => `${prefix.value}: ${title.value.trim()}`)
const draft = computed(
  () =>
    `# ${fullTitle.value}\n\n## ${t('Necesidad')}\n${problem.value.trim()}\n\n## ${t(props.kind === 'suggestion' ? 'Mejora sugerida' : 'Propuesta y resultado esperado')}\n${proposal.value.trim()}${alternatives.value.trim() ? `\n\n## ${t('Alternativas')}\n${alternatives.value.trim()}` : ''}\n\n${t('Área: Comunidad · Preparado desde Radar Cultural')}`,
)
const url = computed(() => {
  const result = new URL(`${repositoryUrl}/issues/new`)
  result.searchParams.set('template', 'feature.yml')
  result.searchParams.set('title', fullTitle.value)
  result.searchParams.set('problem', problem.value.trim())
  result.searchParams.set(
    'proposal',
    `${proposal.value.trim()}\n\n${t('Área: Comunidad · Preparado desde Radar Cultural')}`,
  )
  if (alternatives.value.trim()) result.searchParams.set('alternatives', alternatives.value.trim())
  return result.toString()
})
const longUrl = computed(() => url.value.length > 6000)
const destination = computed(() => {
  if (!longUrl.value) return url.value
  const short = new URL(`${repositoryUrl}/issues/new`)
  short.searchParams.set('template', 'feature.yml')
  short.searchParams.set('title', fullTitle.value)
  return short.toString()
})
async function prepare() {
  prepared.value = true
  copied.value = false
  copyError.value = false
  await nextTick()
  reviewHeading.value?.focus()
}
async function edit() {
  prepared.value = false
  await nextTick()
  document.getElementById(`${props.kind}-title`)?.focus()
}
async function copy() {
  try {
    await navigator.clipboard.writeText(draft.value)
    copied.value = true
    copyError.value = false
  } catch {
    copyError.value = true
  }
}
async function saveNative() {
  if (!props.nativeEnabled || !props.signedIn || savingNative.value) return
  const version = context
  const previousFocus = document.activeElement
  savingNative.value = true
  nativeError.value = ''
  nativeNotice.value = ''
  try {
    await createProposal({
      kind: props.kind,
      title: fullTitle.value,
      body: [
        t('Necesidad'),
        problem.value.trim(),
        t(props.kind === 'suggestion' ? 'Mejora sugerida' : 'Propuesta y resultado esperado'),
        proposal.value.trim(),
        ...(alternatives.value.trim() ? [t('Alternativas'), alternatives.value.trim()] : []),
      ].join('\n\n'),
      links: [],
    })
    if (!alive || version !== context) return
    nativeNotice.value =
      'Borrador guardado en Radar. Revisa el texto en Mis aportaciones y confirma su envío a revisión.'
    nativeRevision.value++
    prepared.value = false
    title.value = ''
    problem.value = ''
    proposal.value = ''
    alternatives.value = ''
    await nextTick()
    if (document.activeElement === document.body || document.activeElement === previousFocus)
      document.getElementById(`${props.kind}-native-board-title`)?.focus()
  } catch (cause) {
    if (alive && version === context)
      nativeError.value = cause instanceof Error ? cause.message : 'No se pudo guardar el borrador.'
  } finally {
    if (alive && version === context) savingNative.value = false
  }
}
</script>

<template>
  <div class="community-composer">
    <p class="community-composer__note" role="status">{{ t(nativeNotice) }}</p>
    <p v-if="nativeError" role="alert">{{ t(nativeError) }}</p>
    <form v-if="!prepared" @submit.prevent="prepare">
      <label :for="`${kind}-title`">{{ t('Título') }}</label
      ><input :id="`${kind}-title`" v-model="title" required maxlength="100" autocomplete="off" />
      <label :for="`${kind}-problem`">{{ t('¿Qué necesitas mejorar?') }}</label
      ><textarea
        :id="`${kind}-problem`"
        v-model="problem"
        required
        rows="4"
        maxlength="600"
        :aria-describedby="`${kind}-privacy`"
      />
      <label :for="`${kind}-proposal`">{{
        t(kind === 'suggestion' ? '¿Qué cambio sugieres?' : '¿Qué propones y a quién le ayuda?')
      }}</label
      ><textarea :id="`${kind}-proposal`" v-model="proposal" required rows="4" maxlength="1400" />
      <template v-if="kind === 'proposal'">
        <label :for="`${kind}-alternatives`">{{
          t('Alternativas que consideraste (opcional)')
        }}</label>
        <textarea :id="`${kind}-alternatives`" v-model="alternatives" rows="3" maxlength="600" />
      </template>
      <p :id="`${kind}-privacy`" class="community-composer__note">
        {{ t('Revisa el texto y evita datos personales, contraseñas o vulnerabilidades.') }}
        {{
          t(
            nativeEnabled
              ? 'Puedes guardar un borrador en Radar con tu cuenta y enviarlo a revisión, o continuar en GitHub.'
              : 'La recepción en Radar no está habilitada. Puedes preparar el texto y continuar en GitHub; este formulario no se guarda automáticamente.',
          )
        }}
      </p>
      <button class="flow-button" type="submit">
        {{ t(kind === 'suggestion' ? 'Revisar sugerencia' : 'Revisar propuesta') }}
        <span aria-hidden="true">↗</span>
      </button>
    </form>
    <div v-else class="community-composer__review">
      <p class="flow-kicker">{{ t('Antes de compartir') }}</p>
      <h3 ref="reviewHeading" tabindex="-1">{{ fullTitle }}</h3>
      <dl>
        <div>
          <dt>{{ t('Necesidad') }}</dt>
          <dd>{{ problem }}</dd>
        </div>
        <div>
          <dt>{{ t(kind === 'suggestion' ? 'Mejora sugerida' : 'Propuesta') }}</dt>
          <dd>{{ proposal }}</dd>
        </div>
        <div v-if="alternatives">
          <dt>{{ t('Alternativas') }}</dt>
          <dd>{{ alternatives }}</dd>
        </div>
      </dl>
      <p class="community-composer__note">
        {{
          t(
            'Continuar abre el formulario del repositorio. Necesitas una cuenta de GitHub y confirmar el envío allí. No se ha publicado nada todavía.',
          )
        }}
      </p>
      <template v-if="nativeEnabled">
        <p class="community-composer__note">
          {{
            t(
              'Guardar en Radar crea un borrador privado. El envío a revisión y la publicación editorial son pasos distintos; no se crea ninguna issue de GitHub.',
            )
          }}
        </p>
        <button
          v-if="signedIn"
          type="button"
          class="flow-button"
          :disabled="savingNative"
          @click="saveNative"
        >
          {{ t(savingNative ? 'Guardando…' : 'Guardar borrador en Radar') }}
        </button>
        <a v-else class="flow-button flow-button--quiet" href="/cuenta/">{{
          t('Entrar para guardar en Radar ↗')
        }}</a>
      </template>
      <p v-if="longUrl" class="community-composer__note">
        {{
          t(
            'El texto es demasiado largo para el enlace. Copia el borrador completo y pégalo en el formulario de GitHub.',
          )
        }}
      </p>
      <div class="community-composer__actions">
        <a class="flow-button" :href="destination" target="_blank" rel="noopener noreferrer"
          >{{ t('Continuar en GitHub') }} <span aria-hidden="true">↗</span></a
        ><button type="button" @click="edit">{{ t('Editar texto') }}</button
        ><button type="button" @click="copy">
          {{ t(copied ? 'Borrador copiado' : 'Copiar borrador') }}
        </button>
      </div>
      <label v-if="copyError" :for="`${kind}-copy`">{{
        t('No se pudo copiar. Selecciona el borrador y cópialo manualmente.')
      }}</label
      ><textarea
        v-if="copyError"
        :id="`${kind}-copy`"
        :value="draft"
        readonly
        rows="7"
        @focus="($event.target as HTMLTextAreaElement).select()"
      />
    </div>
    <NativeProposalBoard
      :kind="kind"
      :available="!!nativeAvailable"
      :enabled="!!nativeEnabled"
      :signed-in="!!signedIn"
      :user-id="userId"
      :revision="nativeRevision"
      @identity-observed="identityObserved"
    />
  </div>
</template>

<style scoped>
.community-composer {
  border: 1px solid var(--line);
  border-radius: 1.5rem;
  background: var(--surface);
  padding: clamp(1.25rem, 3vw, 2rem);
  min-width: 0;
}
form {
  display: grid;
  gap: 0.65rem;
}
label {
  font-size: 0.85rem;
  color: var(--text-soft);
  margin-top: 0.6rem;
}
input,
textarea {
  width: 100%;
  min-width: 0;
  min-height: 44px;
  padding: 0.8rem;
  background: var(--canvas);
  color: var(--text);
  border: 1px solid var(--line-strong);
  border-radius: 0.65rem;
  font: 400 0.95rem/1.5 var(--body);
}
textarea {
  resize: vertical;
}
.community-composer__note {
  color: var(--text-soft);
  font-size: 0.8rem;
  line-height: 1.65;
}
.flow-button {
  justify-self: start;
  margin-top: 0.6rem;
}
h3 {
  margin: 0 0 2rem;
  font: 600 clamp(1.3rem, 2.7vw, 1.8rem)/1.3 var(--display);
  letter-spacing: -0.035em;
  overflow-wrap: anywhere;
}
dl {
  display: grid;
  gap: 1.5rem;
  margin: 0;
}
dt {
  font-size: 0.8rem;
  color: var(--text-soft);
  margin-bottom: 0.4rem;
}
dd {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.6;
}
.community-composer__actions {
  display: flex;
  gap: 0.75rem;
  flex-wrap: wrap;
  align-items: center;
}
.community-composer__actions button {
  min-height: 44px;
  padding: 0.6rem 0.8rem;
  background: var(--canvas);
  border: 1px solid var(--line-strong);
  border-radius: 0.65rem;
  color: var(--text);
  font-size: 0.8rem;
}
</style>
