<script setup lang="ts">
import { t, language } from '../i18n'
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'
import {
  publicProposals,
  ownProposals,
  editProposal,
  discardProposal,
  submitProposal,
  withdrawProposal,
  type ProposalKind,
  type PublicProposal,
  type OwnProposal,
} from '../api/proposals'
import { publicGithubLink } from '../api/github'
import { currentUser, RadarApiError } from '../api/radar'
import RequestLoader from './RequestLoader.vue'
import ConfirmAction from './ConfirmAction.vue'
const props = defineProps<{
  kind: ProposalKind
  available: boolean
  enabled: boolean
  signedIn: boolean
  userId?: string | null
  revision: number
}>()
const emit = defineEmits<{ identityObserved: [userId: string] }>()
const published = ref<PublicProposal[]>([]),
  own = ref<OwnProposal[]>([])
const publicPage = ref(1),
  ownPage = ref(1),
  publicNext = ref(false),
  ownNext = ref(false)
const publicState = ref('idle'),
  ownState = ref('idle'),
  error = ref(''),
  notice = ref(''),
  busy = ref(false)
const editing = ref<OwnProposal | null>(null),
  editTitle = ref(''),
  editBody = ref(''),
  editLinks = ref('')
const pending = ref<{ item: OwnProposal; action: 'submit' | 'withdraw' | 'discard' } | null>(null)
const editChoice = ref<{ item: OwnProposal | null; trigger: Element | null } | null>(null)
const board = ref<HTMLElement | null>(null)
const dirty = computed(
  () =>
    !!editing.value &&
    (editTitle.value !== editing.value.title ||
      editBody.value !== editing.value.body ||
      editLinks.value !== editing.value.links.join('\n')),
)
const publication = ref(false),
  conduct = ref(false),
  dialogError = ref('')
let alive = true,
  publicRequest = 0,
  ownRequest = 0,
  context = 0
const labels = {
  draft: 'Borrador',
  submitted: 'En revisión',
  public: 'Pública',
  withdrawn: 'Retirada',
}
const date = (value: string) =>
  new Intl.DateTimeFormat(language.value === 'es' ? 'es-MX' : language.value, {
    dateStyle: 'medium',
  }).format(new Date(value))
const message = (cause: unknown) =>
  cause instanceof Error ? cause.message : 'No se pudo completar la solicitud.'
async function loadPublic(page = 1) {
  if (!props.available || !props.enabled) {
    publicRequest++
    published.value = []
    publicState.value = 'disabled'
    return
  }
  const version = ++publicRequest
  publicState.value = 'loading'
  try {
    const data = await publicProposals(props.kind, page)
    if (!alive || version !== publicRequest) return
    published.value = data.results
    publicPage.value = page
    publicNext.value = !!data.next
    publicState.value = 'ready'
  } catch {
    if (alive && version === publicRequest) publicState.value = 'error'
  }
}
async function loadOwn(page = 1) {
  if (!props.available || !props.signedIn) {
    ownRequest++
    return
  }
  const version = ++ownRequest
  ownState.value = 'loading'
  try {
    const data = await ownProposals(props.kind, page)
    if (!alive || version !== ownRequest) return
    const user = await currentUser()
    if (!alive || version !== ownRequest) return
    if (props.userId && user.id !== props.userId) {
      clearPrivate()
      ownState.value = 'error'
      emit('identityObserved', user.id)
      return
    }
    own.value = data.results
    ownPage.value = page
    ownNext.value = !!data.next
    ownState.value = 'ready'
  } catch (cause) {
    if (alive && version === ownRequest) {
      if (cause instanceof RadarApiError && [401, 403].includes(cause.status)) {
        clearPrivate()
      }
      ownState.value = 'error'
    }
  }
}
function clearPrivate() {
  const active = document.activeElement
  const wasInside = !!active && !!board.value?.contains(active)
  context++
  ownRequest++
  own.value = []
  editing.value = null
  editTitle.value = ''
  editBody.value = ''
  editLinks.value = ''
  editChoice.value = null
  pending.value = null
  error.value = ''
  notice.value = ''
  busy.value = false
  if (wasInside) void restoreFocus(active, `${props.kind}-own-proposals-title`)
}
function ask(item: OwnProposal, action: 'submit' | 'withdraw' | 'discard') {
  if (busy.value || !props.signedIn || !props.available || (action === 'submit' && !props.enabled))
    return
  if (
    (action === 'submit' || action === 'discard') &&
    editing.value?.id === item.id &&
    dirty.value
  ) {
    error.value = 'Guarda o cancela los cambios antes de continuar.'
    return
  }
  pending.value = { item, action }
  publication.value = false
  conduct.value = false
  dialogError.value = ''
}
async function confirm() {
  if (
    !pending.value ||
    busy.value ||
    !props.signedIn ||
    !props.available ||
    (pending.value.action === 'submit' &&
      (!props.enabled || (editing.value?.id === pending.value.item.id && dirty.value)))
  )
    return
  const version = context
  const previousFocus = document.activeElement
  if (pending.value.action === 'submit' && (!publication.value || !conduct.value)) {
    dialogError.value = 'Confirma ambas declaraciones para enviar a revisión.'
    return
  }
  busy.value = true
  dialogError.value = ''
  error.value = ''
  notice.value = ''
  try {
    const { item, action } = pending.value
    if (action === 'submit') await submitProposal(item.id)
    else if (action === 'withdraw') await withdrawProposal(item.id)
    else await discardProposal(item.id)
    if (!alive || version !== context) return
    if (editing.value?.id === item.id) editing.value = null
    pending.value = null
    notice.value =
      action === 'submit'
        ? 'Enviada a revisión. Todavía no es pública.'
        : action === 'withdraw'
          ? 'Propuesta retirada de la consulta pública.'
          : 'Borrador descartado.'
    published.value = published.value.filter((value) => value.id !== item.id)
    await Promise.all([loadOwn(), loadPublic()])
    if (!alive || version !== context) return
    await restoreFocus(previousFocus, `${props.kind}-own-proposals-title`)
  } catch (cause) {
    if (alive && version === context) dialogError.value = message(cause)
  } finally {
    if (alive && version === context) busy.value = false
  }
}
async function startEdit(item: OwnProposal) {
  if (busy.value || !props.enabled || !props.signedIn) return
  if (editing.value && dirty.value && editing.value.id !== item.id) {
    editChoice.value = { item, trigger: document.activeElement }
    return
  }
  if (editing.value?.id === item.id) return
  await openEdit(item)
}
async function openEdit(item: OwnProposal, focus = true) {
  editing.value = item
  editTitle.value = item.title
  editBody.value = item.body
  editLinks.value = item.links.join('\n')
  error.value = ''
  await nextTick()
  if (focus) document.getElementById(`${props.kind}-native-title`)?.focus()
}
async function restoreFocus(
  previous: Element | null,
  target: string,
  trigger: Element | null = null,
) {
  const dialog = previous?.closest('dialog')
  await nextTick()
  if (dialog?.open)
    await new Promise<void>((resolve) =>
      dialog.addEventListener('close', () => resolve(), { once: true }),
    )
  const active = document.activeElement
  if (
    active === document.body ||
    active === previous ||
    active === trigger ||
    (dialog && dialog.contains(active)) ||
    !active?.isConnected
  ) {
    document.getElementById(target)?.focus()
    return true
  }
  return false
}
function requestCloseEdit() {
  if (busy.value) return
  if (dirty.value) editChoice.value = { item: null, trigger: document.activeElement }
  else {
    const previous = document.activeElement
    editing.value = null
    void restoreFocus(previous, `${props.kind}-own-proposals-title`)
  }
}
async function discardLocalEdit() {
  const previous = document.activeElement
  const next = editChoice.value?.item ?? null
  const trigger = editChoice.value?.trigger ?? null
  editChoice.value = null
  editing.value = null
  if (next) {
    const shouldFocus = await restoreFocus(previous, `${props.kind}-own-proposals-title`, trigger)
    if (props.enabled && props.signedIn) await openEdit(next, shouldFocus)
  } else await restoreFocus(previous, `${props.kind}-own-proposals-title`, trigger)
}
async function saveEdit() {
  if (!editing.value || busy.value || !props.enabled || !props.signedIn || !props.available) return
  const version = context
  const previousFocus = document.activeElement
  const links = editLinks.value
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
  if (links.length > 5) {
    error.value = 'Incluye hasta cinco enlaces públicos, uno por línea.'
    return
  }
  busy.value = true
  error.value = ''
  try {
    await editProposal(editing.value.id, {
      title: editTitle.value.trim(),
      body: editBody.value.trim(),
      links,
    })
    if (!alive || version !== context) return
    editing.value = null
    notice.value = 'Cambios guardados en tu borrador.'
    await loadOwn(ownPage.value)
    if (!alive || version !== context) return
    await restoreFocus(previousFocus, `${props.kind}-own-proposals-title`)
  } catch (cause) {
    if (alive && version === context) error.value = message(cause)
  } finally {
    if (alive && version === context) busy.value = false
  }
}
watch(
  () => [props.available, props.signedIn, props.userId, props.kind] as const,
  (value, previous) => {
    if (previous && value.some((part, index) => part !== previous[index])) {
      const active = document.activeElement
      const wasInside = !!active && !!board.value?.contains(active)
      context++
      ownRequest++
      own.value = []
      ownState.value = 'idle'
      editing.value = null
      editTitle.value = ''
      editBody.value = ''
      editLinks.value = ''
      editChoice.value = null
      pending.value = null
      error.value = ''
      notice.value = ''
      busy.value = false
      if (wasInside) void restoreFocus(active, `${props.kind}-native-board-title`)
    }
  },
  { flush: 'sync' },
)
watch(
  () => [props.available, props.enabled, props.signedIn, props.userId, props.kind, props.revision],
  () => {
    void loadPublic()
    void loadOwn()
  },
  { immediate: true },
)
watch(
  () => props.enabled,
  (enabled) => {
    if (!enabled) {
      context++
      const active = document.activeElement
      const wasInside = !!active && !!board.value?.contains(active)
      editChoice.value = null
      if (pending.value?.action === 'submit') pending.value = null
      busy.value = false
      if (wasInside) void restoreFocus(active, `${props.kind}-own-proposals-title`)
    }
  },
  { flush: 'sync' },
)
onUnmounted(() => {
  alive = false
  publicRequest++
  ownRequest++
})
</script>
<template>
  <section
    v-if="available"
    ref="board"
    class="native-board"
    :aria-label="t(kind === 'suggestion' ? 'Sugerencias en Radar' : 'Propuestas en Radar')"
  >
    <div class="native-board__heading">
      <h3 :id="`${kind}-native-board-title`" tabindex="-1">{{ t('Compartidas en Radar') }}</h3>
      <button type="button" :disabled="publicState === 'loading'" @click="loadPublic(publicPage)">
        {{ t('Actualizar') }}
      </button>
    </div>
    <p class="native-board__note">
      {{
        t(
          'Sólo aparecen las aportaciones aprobadas por revisión editorial. Radar y GitHub conservan conversaciones independientes.',
        )
      }}
    </p>
    <p v-if="publicState === 'disabled'" class="native-board__note">
      {{ t('El canal público de aportaciones está temporalmente cerrado.') }}
    </p>
    <RequestLoader
      v-else-if="publicState === 'loading'"
      :text="t('Consultando aportaciones públicas…')"
    />
    <div v-else-if="publicState === 'error'" role="alert">
      <p>{{ t('No se pudieron consultar las aportaciones de Radar.') }}</p>
      <button type="button" @click="loadPublic(publicPage)">{{ t('Volver a intentar') }}</button>
    </div>
    <p v-else-if="!published.length" class="native-board__note">
      {{ t('Todavía no hay aportaciones aprobadas de este tipo.') }}
    </p>
    <ul v-else class="native-board__list" role="list">
      <li v-for="item in published" :key="item.id">
        <span class="native-board__state"
          >{{ t('Publicada ·') }} {{ date(item.published_at || item.updated_at) }}</span
        >
        <h4>{{ item.title }}</h4>
        <details>
          <summary>{{ t('Leer aportación') }}</summary>
          <p class="native-board__body">{{ item.body }}</p>
          <ul v-if="item.links.length">
            <li v-for="link in item.links" :key="link">
              <a :href="link" target="_blank" rel="noopener noreferrer nofollow">{{ link }}</a>
            </li>
          </ul>
        </details>
        <a
          v-if="item.github_issue_url"
          :href="publicGithubLink(item.github_issue_url)"
          target="_blank"
          rel="noopener noreferrer"
          >{{ t('Issue vinculada en GitHub ↗') }}</a
        >
      </li>
    </ul>
    <nav
      v-if="publicPage > 1 || publicNext"
      class="native-board__actions"
      :aria-label="`Páginas públicas de ${kind === 'suggestion' ? 'sugerencias' : 'propuestas'}`"
    >
      <button
        type="button"
        :disabled="publicPage === 1 || publicState === 'loading'"
        @click="loadPublic(publicPage - 1)"
      >
        {{ t('Anterior') }}</button
      ><span>{{ t('Página') }} {{ publicPage }}</span
      ><button
        type="button"
        :disabled="!publicNext || publicState === 'loading'"
        @click="loadPublic(publicPage + 1)"
      >
        {{ t('Siguiente') }}
      </button>
    </nav>
    <div v-if="signedIn" class="native-board__private">
      <div class="native-board__heading">
        <h3 :id="`${kind}-own-proposals-title`" tabindex="-1">{{ t('Mis aportaciones') }}</h3>
        <button type="button" :disabled="ownState === 'loading'" @click="loadOwn(ownPage)">
          {{ t('Actualizar mis aportaciones') }}
        </button>
      </div>
      <p v-if="!enabled" class="native-board__note">
        {{
          t('La recepción está cerrada. Puedes consultar tus aportaciones y solicitar su retirada.')
        }}
      </p>
      <p role="status" class="native-board__note">{{ t(notice) }}</p>
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <RequestLoader v-if="ownState === 'loading'" :text="t('Consultando tus aportaciones…')" />
      <div v-else-if="ownState === 'error'" role="alert">
        <p>{{ t('No se pudieron consultar tus aportaciones.') }}</p>
        <button type="button" @click="loadOwn(ownPage)">
          {{ t('Reintentar consulta privada') }}
        </button>
      </div>
      <p v-else-if="!own.length" class="native-board__note">
        {{ t('Aún no tienes aportaciones de este tipo en Radar.') }}
      </p>
      <ul v-else class="native-board__list" role="list">
        <li v-for="item in own" :key="item.id">
          <span class="native-board__state">{{ t(labels[item.state]) }}</span>
          <h4>{{ item.title }}</h4>
          <details>
            <summary>{{ t('Revisar mi texto') }}</summary>
            <p class="native-board__body">{{ item.body }}</p>
          </details>
          <div class="native-board__actions">
            <template v-if="item.state === 'draft'"
              ><button v-if="enabled" type="button" :disabled="busy" @click="startEdit(item)">
                {{ t('Editar borrador') }}</button
              ><button v-if="enabled" type="button" :disabled="busy" @click="ask(item, 'submit')">
                {{ t('Enviar a revisión') }}</button
              ><button type="button" :disabled="busy" @click="ask(item, 'discard')">
                {{ t('Descartar borrador') }}
              </button></template
            ><button
              v-if="item.state === 'submitted' || item.state === 'public'"
              type="button"
              :disabled="busy"
              @click="ask(item, 'withdraw')"
            >
              {{ t('Retirar aportación') }}
            </button>
          </div>
        </li>
      </ul>
      <nav
        v-if="ownPage > 1 || ownNext"
        class="native-board__actions"
        :aria-label="t('Páginas de mis aportaciones')"
      >
        <button
          type="button"
          :disabled="ownPage === 1 || ownState === 'loading'"
          @click="loadOwn(ownPage - 1)"
        >
          {{ t('Anterior') }}</button
        ><span>{{ t('Página') }} {{ ownPage }}</span
        ><button
          type="button"
          :disabled="!ownNext || ownState === 'loading'"
          @click="loadOwn(ownPage + 1)"
        >
          {{ t('Siguiente') }}
        </button>
      </nav>
      <form v-if="editing && enabled" class="native-board__edit" @submit.prevent="saveEdit">
        <h4>{{ t('Editar mi borrador') }}</h4>
        <label :for="`${kind}-native-title`">{{ t('Título') }}</label
        ><input :id="`${kind}-native-title`" v-model="editTitle" required maxlength="180" /><label
          :for="`${kind}-native-body`"
          >{{ t('Texto de la aportación') }}</label
        ><textarea
          :id="`${kind}-native-body`"
          v-model="editBody"
          required
          maxlength="6000"
          rows="8"
        /><label :for="`${kind}-native-links`">{{
          t('Enlaces públicos, uno por línea (opcional)')
        }}</label
        ><textarea :id="`${kind}-native-links`" v-model="editLinks" maxlength="2504" rows="3" />
        <div class="native-board__actions">
          <button type="submit" :disabled="busy">{{ t('Guardar cambios') }}</button
          ><button type="button" :disabled="busy" @click="requestCloseEdit">
            {{ t('Cancelar edición') }}
          </button>
        </div>
      </form>
    </div>
    <p v-else class="native-board__note">
      <a href="/cuenta/">{{ t('Entra en tu cuenta') }}</a>
      {{ t('para guardar y enviar una aportación a revisión.') }}
    </p>
    <ConfirmAction
      :open="!!editChoice"
      :title="t('Descartar cambios sin guardar')"
      :description="t('Los cambios de esta edición se perderán.')"
      :action="t('Descartar cambios')"
      @cancel="editChoice = null"
      @confirm="discardLocalEdit"
    />
    <ConfirmAction
      :open="!!pending"
      :title="
        t(
          pending?.action === 'submit'
            ? 'Enviar a revisión'
            : pending?.action === 'withdraw'
              ? 'Retirar mi aportación'
              : 'Descartar borrador',
        )
      "
      :description="pending ? pending.item.title : ''"
      :action="
        t(
          pending?.action === 'submit'
            ? 'Confirmar envío a revisión'
            : pending?.action === 'withdraw'
              ? 'Confirmar retirada'
              : 'Confirmar descarte',
        )
      "
      :busy="busy"
      @cancel="pending = null"
      @confirm="confirm"
    >
      <div v-if="pending?.action === 'submit'" class="native-board__consent">
        <label
          ><input v-model="publication" type="checkbox" />{{
            t(
              'Confirmo que este texto y sus enlaces pueden publicarse después de la revisión editorial.',
            )
          }}</label
        ><label
          ><input v-model="conduct" type="checkbox" /><span
            >{{ t('Confirmo que esta aportación respeta el') }}
            <a href="/codigo-de-conducta/" target="_blank" rel="noopener noreferrer">{{
              t('código de conducta')
            }}</a
            >.</span
          ></label
        >
        <p>{{ t('El envío aún no hace pública la aportación.') }}</p>
      </div>
      <p v-if="dialogError" role="alert">{{ t(dialogError) }}</p>
    </ConfirmAction>
  </section>
</template>
<style scoped>
.native-board {
  margin-top: 2rem;
  padding-top: 2rem;
  border-top: 1px solid var(--line);
  min-width: 0;
}
.native-board h3 {
  font: 600 1.35rem/1.3 var(--display);
  letter-spacing: -0.03em;
  margin: 0;
}
.native-board h4 {
  font: 600 1.05rem/1.4 var(--display);
  margin: 0.6rem 0;
  overflow-wrap: anywhere;
}
.native-board__heading,
.native-board__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.7rem;
  flex-wrap: wrap;
}
.native-board__actions {
  justify-content: start;
  margin-top: 1rem;
}
.native-board__note,
.native-board__state {
  font-size: 0.8rem;
  line-height: 1.65;
  color: var(--text-soft);
}
.native-board__note {
  margin: 1rem 0;
}
.native-board__state {
  color: var(--accent-ink);
}
.native-board__list {
  list-style: none;
  padding: 0;
  margin: 1.25rem 0;
  display: grid;
  gap: 1rem;
}
.native-board__list > li {
  padding: 1.25rem;
  border: 1px solid var(--line);
  border-radius: 1rem;
  background: var(--surface);
  min-width: 0;
}
.native-board__list ul {
  padding-left: 1.2rem;
}
.native-board a {
  overflow-wrap: anywhere;
  font-size: 0.85rem;
  color: var(--accent-ink);
}
.native-board__body {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  line-height: 1.7;
  font-size: 0.9rem;
}
.native-board button,
.native-board summary {
  min-height: 44px;
  font-size: 0.8rem;
}
.native-board summary {
  cursor: pointer;
  padding: 0.65rem 0;
}
.native-board button {
  border: 1px solid var(--line-strong);
  padding: 0.6rem 0.8rem;
  border-radius: 0.7rem;
  background: var(--canvas);
  color: var(--text);
}
.native-board__private {
  padding-top: 2rem;
  margin-top: 2rem;
  border-top: 1px solid var(--line);
}
.native-board__edit {
  display: grid;
  gap: 0.7rem;
  margin-top: 1.5rem;
}
.native-board__edit input,
.native-board__edit textarea {
  width: 100%;
  padding: 0.8rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.7rem;
  background: var(--canvas);
  color: var(--text);
  font: inherit;
}
.native-board__edit label {
  font-size: 0.85rem;
}
.native-board__consent {
  display: grid;
  gap: 1rem;
}
.native-board__consent label {
  display: flex;
  gap: 0.7rem;
  align-items: start;
  font-size: 0.9rem;
  line-height: 1.6;
}
.native-board__consent input {
  width: 18px;
  height: 18px;
  flex: none;
  margin-top: 0.3rem;
  accent-color: var(--accent-ink);
}
</style>
