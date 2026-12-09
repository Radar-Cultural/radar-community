<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { language, t } from '../i18n'
import { currentUser, RadarApiError, type CulturalOrganization } from '../api/radar'
import { searchOrganizations } from '../api/organizations'
import {
  ownOrganizationRequests,
  createOrganizationRequest,
  editOrganizationRequest,
  submitOrganizationRequest,
  withdrawOrganizationRequest,
  type OwnOrganizationRequest,
  type OrganizationRequestKind,
} from '../api/organizationRequests'
import RequestLoader from './RequestLoader.vue'
import ConfirmAction from './ConfirmAction.vue'
const props = defineProps<{ enabled: boolean; diffusor: boolean; userId: string }>()
const emit = defineEmits<{ refreshTeams: []; sessionChanged: [] }>()
const panel = ref<HTMLElement | null>(null),
  sectionHeading = ref<HTMLHeadingElement | null>(null)
const items = ref<OwnOrganizationRequest[]>([]),
  loading = ref(true),
  busy = ref(false)
const page = ref(1),
  hasNext = ref(false),
  listError = ref(''),
  error = ref(''),
  notice = ref('')
const opened = ref(false),
  selected = ref<OwnOrganizationRequest | null>(null)
const heading = ref<HTMLHeadingElement | null>(null)
const kind = ref<OrganizationRequestKind>('create')
const target = ref<CulturalOrganization | null>(null)
const form = ref({ name: '', description: '', website: '', affiliation: '', evidence: '' })
const query = ref(''),
  results = ref<CulturalOrganization[]>([]),
  searchPage = ref(1),
  searchNext = ref(false),
  searched = ref(false),
  searching = ref(false),
  searchError = ref('')
const accuracy = ref(false),
  authority = ref(false),
  withdrawing = ref(false),
  discarding = ref(false)
let pendingTransition: (() => void) | null = null
let alive = true
let identityVersion = 0
let contextVersion = 0
let listVersion = 0
let searchVersion = 0
let mutationVersion = 0
const labels = {
  draft: 'Borrador',
  submitted: 'En revisión',
  approved: 'Aprobada',
  rejected: 'Rechazada',
  withdrawn: 'Retirada',
  expired: 'Caducada',
}
const canWrite = computed(() => props.enabled && props.diffusor)
const editable = computed(
  () => canWrite.value && (!selected.value || selected.value.state === 'draft'),
)
const payload = computed(() => ({
  ...(kind.value === 'create'
    ? { name: form.value.name, description: form.value.description, website: form.value.website }
    : {}),
  affiliation: form.value.affiliation,
  evidence_urls: form.value.evidence
    .split('\n')
    .map((v) => v.trim())
    .filter(Boolean),
}))
const dirty = computed(
  () =>
    selected.value &&
    (form.value.name !== selected.value.name ||
      form.value.description !== selected.value.description ||
      form.value.website !== selected.value.website ||
      form.value.affiliation !== selected.value.affiliation ||
      JSON.stringify(payload.value.evidence_urls) !== JSON.stringify(selected.value.evidence_urls)),
)
const unsaved = computed(
  () =>
    opened.value &&
    (selected.value
      ? !!dirty.value
      : kind.value !== 'create' ||
        !!target.value ||
        Object.values(form.value).some((value) => value.trim() !== '')),
)
const date = (value: string) =>
  new Intl.DateTimeFormat(language.value, { dateStyle: 'medium' }).format(new Date(value))
function message(cause: unknown) {
  return cause instanceof Error ? cause.message : t('No se pudo completar. Vuelve a intentar.')
}
function denied(cause: unknown) {
  return cause instanceof RadarApiError && [401, 403].includes(cause.status)
}
function invalidateSearch() {
  searchVersion++
  results.value = []
  searchPage.value = 1
  searchNext.value = false
  searched.value = false
  searching.value = false
  searchError.value = ''
}
function clearPrivate() {
  identityVersion++
  contextVersion++
  listVersion++
  mutationVersion++
  invalidateSearch()
  items.value = []
  page.value = 1
  hasNext.value = false
  selected.value = null
  opened.value = false
  kind.value = 'create'
  target.value = null
  form.value = { name: '', description: '', website: '', affiliation: '', evidence: '' }
  query.value = ''
  accuracy.value = authority.value = false
  withdrawing.value = false
  discarding.value = false
  pendingTransition = null
  busy.value = false
  loading.value = false
  error.value = ''
  notice.value = ''
}
function sessionChanged(refreshAccount = false) {
  clearPrivate()
  listError.value = t('Tu sesión cambió. Vuelve a consultar tu cuenta.')
  if (refreshAccount) emit('sessionChanged')
}
async function load(number = page.value, refreshTeams = false) {
  const request = ++listVersion
  const identity = identityVersion
  const userId = props.userId
  const latest = () =>
    alive && request === listVersion && identity === identityVersion && userId === props.userId
  loading.value = true
  listError.value = ''
  try {
    const data = await ownOrganizationRequests(number)
    if (!latest()) return
    const user = await currentUser()
    if (!latest()) return
    if (user.id !== userId) {
      sessionChanged(true)
      return
    }
    items.value = data.results
    hasNext.value = !!data.next
    page.value = number
    if (selected.value) {
      const updated = data.results.find((item) => item.id === selected.value?.id)
      if (updated && !dirty.value) select(updated, false)
    }
    if (refreshTeams) emit('refreshTeams')
  } catch (cause) {
    if (!latest()) return
    if (denied(cause)) {
      sessionChanged()
      return
    }
    listError.value = message(cause)
  } finally {
    if (latest()) loading.value = false
  }
}
async function focusForm() {
  await nextTick()
  heading.value?.focus()
}
function select(item: OwnOrganizationRequest, focus = true) {
  contextVersion++
  invalidateSearch()
  selected.value = item
  kind.value = item.kind
  target.value = item.organization
  form.value = {
    name: item.name,
    description: item.description,
    website: item.website,
    affiliation: item.affiliation,
    evidence: item.evidence_urls.join('\n'),
  }
  accuracy.value = authority.value = false
  error.value = ''
  opened.value = true
  if (focus) void focusForm()
}
function start() {
  contextVersion++
  invalidateSearch()
  selected.value = null
  kind.value = 'create'
  target.value = null
  form.value = { name: '', description: '', website: '', affiliation: '', evidence: '' }
  query.value = ''
  error.value = ''
  notice.value = ''
  accuracy.value = authority.value = false
  opened.value = true
  void focusForm()
}
function requestTransition(next: () => void) {
  if (busy.value || loading.value || discarding.value) return
  if (!unsaved.value) {
    next()
    return
  }
  const identity = identityVersion
  const userId = props.userId
  pendingTransition = () => {
    if (alive && identity === identityVersion && userId === props.userId) next()
  }
  discarding.value = true
}
function closeForm() {
  opened.value = false
  contextVersion++
  invalidateSearch()
}
function cancelDiscard() {
  pendingTransition = null
  discarding.value = false
}
async function confirmDiscard() {
  const next = pendingTransition
  pendingTransition = null
  const dialog = panel.value?.querySelector<HTMLDialogElement>('dialog[data-request-discard]')
  discarding.value = false
  await nextTick()
  if (dialog?.open)
    await new Promise<void>((resolve) =>
      dialog.addEventListener('close', () => resolve(), { once: true }),
    )
  if (!alive || !next) return
  next()
  await nextTick()
  const focused = document.activeElement
  if ((focused === document.body || !focused?.isConnected) && panel.value?.isConnected)
    (opened.value ? heading.value : sectionHeading.value)?.focus()
}
function onKindChange() {
  contextVersion++
  target.value = null
  query.value = ''
  invalidateSearch()
}
function onQueryChange() {
  target.value = null
  invalidateSearch()
}
async function search(number = 1) {
  const request = ++searchVersion
  const context = contextVersion
  const identity = identityVersion
  const userId = props.userId
  const term = query.value.trim()
  const latest = () =>
    alive &&
    request === searchVersion &&
    context === contextVersion &&
    identity === identityVersion &&
    userId === props.userId &&
    kind.value === 'claim' &&
    !selected.value &&
    opened.value &&
    term === query.value.trim()
  searching.value = true
  searchError.value = ''
  searched.value = false
  try {
    const data = await searchOrganizations(term, number)
    if (!latest()) return
    results.value = data.results
    searchPage.value = number
    searchNext.value = !!data.next
    searched.value = true
  } catch (cause) {
    if (latest()) searchError.value = message(cause)
  } finally {
    if (latest()) searching.value = false
  }
}
function startMutation() {
  const request = ++mutationVersion
  const identity = identityVersion
  const context = contextVersion
  const userId = props.userId
  busy.value = true
  error.value = ''
  notice.value = ''
  const active = () =>
    alive && request === mutationVersion && identity === identityVersion && userId === props.userId
  return { active, sameContext: () => active() && context === contextVersion }
}
async function mutationError(cause: unknown, active: () => boolean) {
  if (!active()) return
  if (denied(cause)) {
    sessionChanged()
    return
  }
  if (active()) error.value = message(cause)
}
function updateListed(item: OwnOrganizationRequest) {
  items.value = items.value.map((listed) => (listed.id === item.id ? item : listed))
}
async function save() {
  if (!editable.value || busy.value || loading.value) return
  if (kind.value === 'claim' && !selected.value && !target.value) {
    error.value = t('Selecciona una organización pública antes de guardar.')
    return
  }
  const mutation = startMutation()
  try {
    const item = selected.value
      ? await editOrganizationRequest(selected.value.id, payload.value)
      : await createOrganizationRequest({
          ...payload.value,
          kind: kind.value,
          ...(kind.value === 'claim' ? { organization_id: target.value!.id } : {}),
        })
    if (!mutation.sameContext()) return
    select(item, false)
    updateListed(item)
    notice.value = t('Solicitud guardada en privado. Aún no se ha enviado.')
    await load(1)
  } catch (cause) {
    await mutationError(cause, mutation.active)
  } finally {
    if (mutation.active()) busy.value = false
  }
}
async function submit() {
  if (
    !selected.value ||
    !editable.value ||
    dirty.value ||
    !accuracy.value ||
    !authority.value ||
    busy.value ||
    loading.value
  )
    return
  const mutation = startMutation()
  try {
    const item = await submitOrganizationRequest(selected.value!.id)
    if (!mutation.sameContext()) return
    select(item, false)
    updateListed(item)
    notice.value = t('Solicitud enviada a revisión. Consulta aquí la respuesta.')
    await load(1)
  } catch (cause) {
    await mutationError(cause, mutation.active)
  } finally {
    if (mutation.active()) busy.value = false
  }
}
async function withdraw() {
  if (!selected.value || busy.value || loading.value) return
  const item = selected.value
  const mutation = startMutation()
  try {
    await withdrawOrganizationRequest(item.id)
    if (!mutation.sameContext()) return
    const withdrawn = { ...item, state: 'withdrawn' as const }
    select(withdrawn, false)
    updateListed(withdrawn)
    withdrawing.value = false
    notice.value = t('Solicitud retirada. No se concedieron accesos.')
    const dialog = panel.value?.querySelector<HTMLDialogElement>('dialog[data-request-withdraw]')
    await nextTick()
    if (dialog?.open)
      await new Promise<void>((resolve) =>
        dialog.addEventListener('close', () => resolve(), { once: true }),
      )
    if (mutation.active() && panel.value?.isConnected) {
      const focused = document.activeElement
      if (focused === document.body || !focused?.isConnected) heading.value?.focus()
    }
    await load(1)
  } catch (cause) {
    await mutationError(cause, mutation.active)
    if (mutation.active()) withdrawing.value = false
  } finally {
    if (mutation.active()) busy.value = false
  }
}
function beforeUnload(event: BeforeUnloadEvent) {
  if (!unsaved.value) return
  event.preventDefault()
  event.returnValue = ''
}
watch(
  () => props.userId,
  () => {
    clearPrivate()
    listError.value = ''
    void load(1)
  },
  { flush: 'sync' },
)
onMounted(() => {
  window.addEventListener('beforeunload', beforeUnload)
  void load(1)
})
onUnmounted(() => {
  alive = false
  clearPrivate()
  window.removeEventListener('beforeunload', beforeUnload)
})
</script>

<template>
  <section
    id="solicitudes-organizacion"
    ref="panel"
    class="org-intake"
    aria-labelledby="org-intake-title"
  >
    <h2 id="org-intake-title" ref="sectionHeading" tabindex="-1">
      {{ t('Tu organización en Radar') }}
    </h2>
    <p>
      {{
        t(
          'Solicita el alta o acceso inicial. Una revisión humana comprueba la representación antes de conceder administración; no publica eventos automáticamente.',
        )
      }}
    </p>
    <p v-if="!enabled" class="flow-note">
      {{ t('La recepción de solicitudes está pausada. Puedes consultar o retirar las tuyas.') }}
    </p>
    <p v-else-if="!diffusor" class="flow-note">
      {{ t('Activa tu perfil difusor para solicitar una organización.') }}
      <a href="#perfil">{{ t('Ir a mi perfil') }}</a>
    </p>
    <p class="flow-note">
      {{
        t(
          'Tu solicitud es privada. Consulta finalidades y conservación en el aviso de privacidad; el estado se revisa aquí, sin promesa de correo automático.',
        )
      }}
      <a href="/privacidad/">{{ t('Aviso de privacidad') }}</a> ·
      <a href="/terminos/">{{ t('Términos y condiciones') }}</a>
    </p>
    <div class="actions">
      <button
        v-if="canWrite"
        type="button"
        :disabled="busy || loading"
        @click="requestTransition(start)"
      >
        {{ t('Nueva solicitud') }}
      </button>
      <button type="button" :disabled="loading || busy" @click="load(1, true)">
        {{ t('Actualizar solicitudes y equipos') }}
      </button>
      <a href="/organizaciones/">{{ t('Ver organizaciones públicas') }}</a>
    </div>
    <RequestLoader v-if="loading && !busy" :text="t('Cargando solicitudes…')" />
    <p v-if="listError" role="alert">
      {{ listError }} <button type="button" @click="load()">{{ t('Reintentar') }}</button>
    </p>
    <p v-if="!loading && !listError && !items.length">
      {{ t('Aún no tienes solicitudes de organización.') }}
    </p>
    <ul v-if="items.length" class="requests">
      <li v-for="item in items" :key="item.id">
        <div>
          <strong>{{ item.name || t('Alta sin nombre') }}</strong>
          <p>{{ t(labels[item.state]) }} · {{ date(item.updated_at) }}</p>
        </div>
        <button
          type="button"
          :disabled="busy || loading"
          :aria-label="`${t('Ver solicitud')}: ${item.name || t('Alta sin nombre')}`"
          @click="requestTransition(() => select(item))"
        >
          {{ t('Ver solicitud') }}
        </button>
      </li>
    </ul>
    <nav v-if="page > 1 || hasNext" :aria-label="t('Páginas de solicitudes')" class="actions">
      <button type="button" :disabled="page === 1 || loading || busy" @click="load(page - 1)">
        {{ t('Anterior') }}</button
      ><span>{{ t('Página') }} {{ page }}</span
      ><button type="button" :disabled="!hasNext || loading || busy" @click="load(page + 1)">
        {{ t('Siguiente') }}
      </button>
    </nav>
    <p v-if="notice" role="status">{{ notice }}</p>
    <div v-if="opened" class="request-form" :aria-busy="busy">
      <div class="actions spread">
        <h3 ref="heading" tabindex="-1">
          {{ t(selected ? 'Detalle de la solicitud' : 'Nueva solicitud') }}
        </h3>
        <button type="button" :disabled="busy || loading" @click="requestTransition(closeForm)">
          {{ t('Cerrar') }}
        </button>
      </div>
      <p v-if="selected">
        {{ t(labels[selected.state])
        }}<template v-if="selected.expires_at && selected.state === 'submitted'">
          · {{ t('Caduca') }} {{ date(selected.expires_at) }}</template
        >
      </p>
      <p v-if="selected?.feedback" class="feedback">{{ selected.feedback }}</p>
      <p v-if="selected?.state === 'approved'">
        {{
          t(
            'El acceso aprobado aparece en Tus equipos. Usa cuentas personales e invitaciones para colaborar.',
          )
        }}
        <a href="#equipos">{{ t('Ir a mis equipos') }}</a>
      </p>
      <form v-if="editable" @submit.prevent="save">
        <label
          >{{ t('Tipo de solicitud')
          }}<select v-model="kind" :disabled="!!selected || busy" @change="onKindChange">
            <option value="create">{{ t('Dar de alta una organización') }}</option>
            <option value="claim">{{ t('Acceso inicial a una organización existente') }}</option>
          </select></label
        >
        <template v-if="kind === 'claim'">
          <p>
            {{
              t(
                'Si el equipo ya tiene integrantes, solicita una invitación a su administración. Este trámite no transfiere ni recupera accesos revocados.',
              )
            }}
          </p>
          <div v-if="!selected" class="lookup">
            <label
              >{{ t('Buscar organización pública')
              }}<input
                v-model="query"
                type="search"
                maxlength="120"
                :disabled="searching || busy || loading"
                @input="onQueryChange"
                @keydown.enter.prevent="search(1)"
            /></label>
            <button type="button" :disabled="searching || busy || loading" @click="search(1)">
              {{ t('Buscar') }}
            </button>
            <RequestLoader v-if="searching" :text="t('Buscando organizaciones…')" />
            <p v-if="searchError" role="alert">{{ searchError }}</p>
            <p v-if="searched && !results.length">
              {{ t('No hay organizaciones con esa búsqueda.') }}
            </p>
            <ul v-if="results.length" class="search-results">
              <li v-for="org in results" :key="org.id">
                <button type="button" :aria-pressed="target?.id === org.id" @click="target = org">
                  {{ org.name }}<span v-if="target?.id === org.id"> · {{ t('Seleccionada') }}</span>
                </button>
              </li>
            </ul>
            <div v-if="searched && (searchPage > 1 || searchNext)" class="actions">
              <button
                type="button"
                :disabled="searchPage === 1 || searching || busy"
                @click="search(searchPage - 1)"
              >
                {{ t('Anterior') }}</button
              ><button
                type="button"
                :disabled="!searchNext || searching || busy"
                @click="search(searchPage + 1)"
              >
                {{ t('Siguiente') }}
              </button>
            </div>
          </div>
          <p v-if="target || selected">
            <strong>{{ t('Organización seleccionada') }}:</strong>
            {{ target?.name || selected?.name }}
          </p>
        </template>
        <template v-else>
          <label
            >{{ t('Nombre oficial de la organización')
            }}<input v-model="form.name" maxlength="255" :disabled="busy || loading"
          /></label>
          <label
            >{{ t('Descripción pública propuesta (opcional)')
            }}<textarea
              v-model="form.description"
              rows="3"
              maxlength="5000"
              :disabled="busy || loading"
            />
          </label>
          <label
            >{{ t('Sitio oficial (opcional)')
            }}<input
              v-model="form.website"
              type="url"
              maxlength="200"
              :disabled="busy || loading"
              placeholder="https://"
          /></label>
        </template>
        <label
          >{{ t('Tu vínculo con la organización')
          }}<textarea
            v-model="form.affiliation"
            rows="3"
            maxlength="2000"
            :disabled="busy || loading"
          />
        </label>
        <label
          >{{ t('Fuentes públicas (una URL por línea, máximo cinco)')
          }}<textarea
            v-model="form.evidence"
            rows="3"
            maxlength="2504"
            :disabled="busy || loading"
            spellcheck="false"
          />
        </label>
        <p class="flow-note">
          {{
            t(
              'Usa texto plano y fuentes oficiales públicas. No incluyas documentos de identidad, contraseñas, enlaces privados o datos sensibles. La solicitud y las fuentes no se publican.',
            )
          }}
        </p>
        <button class="flow-button" type="submit" :disabled="busy || loading">
          {{ t('Guardar borrador privado') }}
        </button>
      </form>
      <div v-else-if="selected" class="read-details">
        <p>
          {{
            t(
              selected.kind === 'create'
                ? 'Dar de alta una organización'
                : 'Acceso inicial a una organización existente',
            )
          }}
        </p>
        <p>
          <strong>{{ t('Tu vínculo con la organización') }}:</strong> {{ selected.affiliation }}
        </p>
        <p v-if="selected.description">{{ selected.description }}</p>
        <ul>
          <li v-for="url in selected.evidence_urls" :key="url">
            <a :href="url" target="_blank" rel="noopener noreferrer">{{ url }}</a>
          </li>
        </ul>
      </div>
      <div v-if="selected?.state === 'draft' && canWrite" class="submission">
        <p>
          {{
            t(
              dirty
                ? 'Guarda los cambios antes de enviar.'
                : 'Antes de enviar, comprueba el nombre, tu vínculo y las fuentes públicas.',
            )
          }}
        </p>
        <label class="check"
          ><input v-model="accuracy" type="checkbox" :disabled="busy || loading" />{{
            t('Confirmo que los datos y fuentes son correctos.')
          }}</label
        >
        <label class="check"
          ><input v-model="authority" type="checkbox" :disabled="busy || loading" />{{
            t('Tengo autorización para representar a esta organización.')
          }}</label
        >
        <button
          class="flow-button"
          type="button"
          :disabled="busy || !!dirty || !accuracy || !authority"
          @click="submit"
        >
          {{ t('Enviar solicitud a revisión') }}
        </button>
      </div>
      <p v-if="error" role="alert">{{ error }}</p>
      <RequestLoader v-if="busy" :text="t('Guardando…')" />
      <button
        v-if="selected && ['draft', 'submitted'].includes(selected.state)"
        type="button"
        :disabled="busy || loading"
        @click="withdrawing = true"
      >
        {{ t('Retirar solicitud') }}
      </button>
    </div>
    <ConfirmAction
      data-request-withdraw
      :open="withdrawing"
      :busy="busy"
      :title="t('Retirar solicitud')"
      :description="
        t('Se detendrá su revisión y no se concederán accesos. Podrás preparar otra solicitud.')
      "
      :action="t('Retirar solicitud')"
      @confirm="withdraw"
      @cancel="withdrawing = false"
    />
    <ConfirmAction
      data-request-discard
      :open="discarding"
      :title="t('Descartar cambios sin guardar')"
      :description="t('Se perderán los cambios que aún no guardaste en esta solicitud.')"
      :action="t('Descartar cambios')"
      @confirm="confirmDiscard"
      @cancel="cancelDiscard"
    />
  </section>
</template>

<style scoped>
.org-intake {
  scroll-margin-top: calc(var(--header) + 2rem);
}
h2,
h3 {
  font-family: var(--display);
  line-height: 1.3;
  letter-spacing: -0.035em;
}
h2 {
  font-size: 1.65rem;
  margin-top: 0;
}
h3 {
  font-size: 1.2rem;
  margin: 0;
}
p {
  line-height: 1.7;
  overflow-wrap: anywhere;
}
a {
  color: var(--accent-ink);
  text-underline-offset: 0.2em;
}
button,
input,
select,
textarea {
  font: inherit;
  color: var(--text);
  background: var(--canvas);
  border: 1px solid var(--line-strong);
  border-radius: 0.65rem;
  min-height: 44px;
  max-width: 100%;
}
button {
  padding: 0.65rem 1rem;
  cursor: pointer;
}
button:disabled {
  opacity: 0.55;
  cursor: default;
}
button[aria-pressed='true'] {
  border-color: var(--accent-ink);
  background: var(--surface);
}
input,
select,
textarea {
  width: 100%;
  padding: 0.7rem;
  box-sizing: border-box;
}
textarea {
  resize: vertical;
}
form,
label {
  display: grid;
  gap: 0.6rem;
}
form {
  gap: 1.1rem;
}
label {
  font-weight: 600;
  font-size: 0.95rem;
}
label.check {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  font-weight: 400;
  line-height: 1.6;
}
label.check input {
  width: 1.1rem;
  min-height: 1.1rem;
  flex: none;
  margin-top: 0.25rem;
}
.actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.7rem;
  margin-block: 1rem;
}
.spread {
  justify-content: space-between;
}
.requests,
.search-results {
  list-style: none;
  padding: 0;
}
.requests li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  border-block-end: 1px solid var(--line);
  padding: 1rem 0;
}
.requests strong {
  overflow-wrap: anywhere;
}
.requests li p {
  margin: 0.3rem 0 0;
  color: var(--text-soft);
  font-size: 0.9rem;
}
.requests li button {
  flex: none;
}
.request-form {
  border: 1px solid var(--line-strong);
  border-radius: 1rem;
  padding: clamp(1rem, 3vw, 1.7rem);
  margin-block: 1.5rem;
}
.request-form .actions:first-child {
  margin-top: 0;
}
.submission {
  display: grid;
  gap: 1rem;
  border-block-start: 1px solid var(--line);
  padding-block: 1rem;
  margin-block-start: 1.5rem;
}
.submission p {
  margin: 0;
}
.request-form > button {
  margin-top: 1rem;
}
.search-results li + li {
  margin-top: 0.5rem;
}
.search-results button {
  text-align: start;
  width: 100%;
}
.feedback {
  border-inline-start: 3px solid var(--accent-ink);
  padding-inline-start: 1rem;
}
.read-details ul {
  padding-inline-start: 1.2rem;
  overflow-wrap: anywhere;
}
@media (max-width: 480px) {
  .requests li {
    align-items: flex-start;
    flex-direction: column;
  }
  .requests li button {
    align-self: flex-start;
  }
}
</style>
