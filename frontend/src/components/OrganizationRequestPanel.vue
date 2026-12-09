<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { language, t } from '../i18n'
import type { CulturalOrganization } from '../api/radar'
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
const props = defineProps<{ enabled: boolean; diffusor: boolean }>()
const emit = defineEmits<{ refreshTeams: [] }>()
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
  withdrawing = ref(false)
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
const date = (value: string) =>
  new Intl.DateTimeFormat(language.value, { dateStyle: 'medium' }).format(new Date(value))
function message(cause: unknown) {
  return cause instanceof Error ? cause.message : t('No se pudo completar. Vuelve a intentar.')
}
async function load(number = page.value, refreshTeams = false) {
  loading.value = true
  listError.value = ''
  try {
    const data = await ownOrganizationRequests(number)
    items.value = data.results
    hasNext.value = !!data.next
    page.value = number
    if (selected.value) {
      const updated = data.results.find((item) => item.id === selected.value?.id)
      if (updated && !dirty.value) select(updated, false)
    }
    if (refreshTeams) emit('refreshTeams')
  } catch (cause) {
    listError.value = message(cause)
  } finally {
    loading.value = false
  }
}
async function focusForm() {
  await nextTick()
  heading.value?.focus()
}
function select(item: OwnOrganizationRequest, focus = true) {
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
  selected.value = null
  kind.value = 'create'
  target.value = null
  form.value = { name: '', description: '', website: '', affiliation: '', evidence: '' }
  results.value = []
  searched.value = false
  query.value = ''
  searchError.value = ''
  error.value = ''
  notice.value = ''
  accuracy.value = authority.value = false
  opened.value = true
  void focusForm()
}
async function search(number = 1) {
  searching.value = true
  searchError.value = ''
  searched.value = false
  try {
    const data = await searchOrganizations(query.value.trim(), number)
    results.value = data.results
    searchPage.value = number
    searchNext.value = !!data.next
    searched.value = true
  } catch (cause) {
    searchError.value = message(cause)
  } finally {
    searching.value = false
  }
}
async function save() {
  if (!editable.value || busy.value || loading.value) return
  if (kind.value === 'claim' && !selected.value && !target.value) {
    error.value = t('Selecciona una organización pública antes de guardar.')
    return
  }
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    const item = selected.value
      ? await editOrganizationRequest(selected.value.id, payload.value)
      : await createOrganizationRequest({
          ...payload.value,
          kind: kind.value,
          ...(kind.value === 'claim' ? { organization_id: target.value!.id } : {}),
        })
    select(item, false)
    notice.value = t('Solicitud guardada en privado. Aún no se ha enviado.')
    await load(1)
  } catch (cause) {
    error.value = message(cause)
  } finally {
    busy.value = false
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
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    select(await submitOrganizationRequest(selected.value.id), false)
    notice.value = t('Solicitud enviada a revisión. Consulta aquí la respuesta.')
    await load(1)
  } catch (cause) {
    error.value = message(cause)
  } finally {
    busy.value = false
  }
}
async function withdraw() {
  if (!selected.value || busy.value) return
  busy.value = true
  error.value = ''
  notice.value = ''
  try {
    await withdrawOrganizationRequest(selected.value.id)
    selected.value = null
    opened.value = false
    withdrawing.value = false
    notice.value = t('Solicitud retirada. No se concedieron accesos.')
    await load(1)
  } catch (cause) {
    error.value = message(cause)
    withdrawing.value = false
  } finally {
    busy.value = false
  }
}
onMounted(() => void load(1))
</script>

<template>
  <section id="solicitudes-organizacion" class="org-intake" aria-labelledby="org-intake-title">
    <h2 id="org-intake-title">{{ t('Tu organización en Radar') }}</h2>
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
      <button v-if="canWrite" type="button" :disabled="busy || loading" @click="start">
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
          @click="select(item)"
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
        <button type="button" :disabled="busy || loading" @click="opened = false">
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
          }}<select v-model="kind" :disabled="!!selected || busy" @change="target = null">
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
