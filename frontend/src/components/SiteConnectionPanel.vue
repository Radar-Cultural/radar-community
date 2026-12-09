<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { ownOrganizations, type Membership } from '../api/teams'
import { RadarApiError } from '../api/radar'
import { t } from '../i18n'
import {
  siteIntegrations,
  createSite,
  getSite,
  verifySite,
  revokeSite,
  issueCredential,
  revokeCredential,
  rotateCredential,
  siteActivity,
  type SiteIntegration,
  type SiteCredential,
  type SiteExchange,
  type SiteScope,
} from '../api/integrations'
import { backendPortal } from '../api/links'
import RequestLoader from './RequestLoader.vue'
import ConfirmAction from './ConfirmAction.vue'
const props = defineProps<{ enabled: boolean; userId: string }>()
const panel = ref<HTMLElement | null>(null),
  heading = ref<HTMLElement | null>(null)
const groups = ref<Membership[]>([]),
  groupPage = ref(1),
  groupNext = ref(false),
  slug = ref('')
const sites = ref<SiteIntegration[]>([]),
  selected = ref<SiteIntegration | null>(null),
  sitePage = ref(1),
  siteNext = ref(false)
const activity = ref<SiteExchange[]>([]),
  activityPage = ref(1),
  activityNext = ref(false),
  activityLoading = ref(false),
  activityError = ref('')
const loading = ref(true),
  sitesLoading = ref(false),
  busy = ref(false),
  error = ref(''),
  notice = ref('')
const siteName = ref(''),
  domain = ref(''),
  sync = ref(true),
  propose = ref(false),
  expires = ref(30)
const secret = ref(''),
  reveal = ref(false),
  copied = ref(false),
  copyError = ref(false)
const pending = ref<{
    action: 'site' | 'credential' | 'rotate'
    credential?: SiteCredential
  } | null>(null),
  dialogError = ref('')
const canIssue = computed(
  () => props.enabled && selected.value?.status === 'active' && selected.value.enabled,
)
const statuses = {
  domain_pending: 'Dominio pendiente',
  active: 'Activa',
  revoked: 'Revocada',
  organization_unverified: 'Organización sin verificar',
  disabled: 'Intercambio desactivado',
}
const exchangeLabels: Record<string, string> = {
  domain_pending: 'Dominio pendiente',
  dns_not_verified: 'Registro DNS no verificado',
  domain_verified: 'Dominio verificado',
  credential_issued: 'Credencial emitida',
  revoked: 'Revocado',
  pending_review: 'En revisión',
  accepted: 'Aceptado',
  rejected: 'Rechazado',
  idempotent: 'Recibido anteriormente, sin duplicar',
  ok: 'Correcto',
  created: 'Creación',
  verify: 'Verificación DNS',
  issued: 'Emisión de credencial',
  rotated: 'Rotación de credencial',
  credential_revoked: 'Revocación de credencial',
  proposal: 'Propuesta de evento',
  review: 'Revisión editorial',
  sync: 'Consulta de cambios',
}
const exchangeLabel = (value: string) => exchangeLabels[value] || value
let alive = true,
  contextVersion = 0,
  groupsVersion = 0,
  sitesVersion = 0,
  detailVersion = 0,
  activityVersion = 0,
  mutationVersion = 0
const denied = (cause: unknown) =>
  cause instanceof RadarApiError && [401, 403, 404].includes(cause.status)
function context(id?: string) {
  return { version: contextVersion, userId: props.userId, slug: slug.value, id }
}
function current(snapshot: ReturnType<typeof context>) {
  return (
    alive &&
    snapshot.version === contextVersion &&
    snapshot.userId === props.userId &&
    snapshot.slug === slug.value &&
    (!snapshot.id || snapshot.id === selected.value?.id)
  )
}
const message = (cause: unknown) =>
  cause instanceof Error ? cause.message : 'No se pudo completar la solicitud.'
const date = (value: string | null) =>
  value
    ? new Intl.DateTimeFormat('es-MX', { dateStyle: 'medium', timeStyle: 'short' }).format(
        new Date(value),
      )
    : 'Sin registro'
function clearSecret() {
  const focused = document.activeElement
  const removed =
    focused instanceof HTMLElement &&
    panel.value?.contains(focused) &&
    !!focused.closest('.connection-secret')
  secret.value = ''
  reveal.value = false
  copied.value = false
  copyError.value = false
  if (removed) void restoreFocus(focused as HTMLElement, 'detail')
}
async function restoreFocus(previous: HTMLElement, target: 'panel' | 'detail' = 'panel') {
  await nextTick()
  const dialog = previous.closest('dialog')
  if (dialog?.open)
    await new Promise<void>((resolve) =>
      dialog.addEventListener('close', () => resolve(), { once: true }),
    )
  if (!alive) return
  const focused = document.activeElement
  if (
    (!previous.isConnected || !!previous.closest('dialog:not([open])')) &&
    (focused === previous || focused === document.body || !focused?.isConnected)
  )
    (target === 'detail' && selected.value
      ? document.getElementById('connection-detail-title')
      : heading.value
    )?.focus()
}
function hideSecret() {
  clearSecret()
  document.getElementById('connection-detail-title')?.focus()
}
function clearSelection(preserveBusy = false) {
  const focused = document.activeElement
  const restore =
    focused instanceof HTMLElement &&
    panel.value?.contains(focused) &&
    !!focused.closest('.connection-detail, dialog')
  detailVersion++
  activityVersion++
  clearSecret()
  pending.value = null
  dialogError.value = ''
  selected.value = null
  activity.value = []
  activityError.value = ''
  activityLoading.value = false
  if (!preserveBusy) busy.value = false
  if (restore && focused instanceof HTMLElement) void restoreFocus(focused)
}
function clearPrivate() {
  const focused = document.activeElement
  const restore =
    focused instanceof HTMLElement &&
    panel.value?.contains(focused) &&
    !!focused.closest('.connection-list, .connection-actions')
  contextVersion++
  sitesVersion++
  mutationVersion++
  clearSelection()
  sites.value = []
  sitePage.value = 1
  siteNext.value = false
  sitesLoading.value = false
  notice.value = ''
  if (restore && focused instanceof HTMLElement) void restoreFocus(focused)
}
async function reconcileAccess() {
  clearPrivate()
  groups.value = []
  slug.value = ''
  groupPage.value = 1
  groupNext.value = false
  await loadGroups()
}
async function loadGroups(page = 1) {
  const request = ++groupsVersion
  const userId = props.userId
  const latest = () => alive && userId === props.userId && request === groupsVersion
  const focused = document.activeElement
  loading.value = true
  error.value = ''
  if (
    focused instanceof HTMLElement &&
    panel.value?.contains(focused) &&
    !!focused.closest('.connection-list, .connection-actions')
  )
    void restoreFocus(focused)
  try {
    const data = await ownOrganizations(page)
    if (!latest()) return
    const admins = data.results.filter(
      (item) => item.active && item.role === 'admin' && item.organization.verified,
    )
    groups.value = page === 1 ? admins : [...groups.value, ...admins]
    groupPage.value = page
    groupNext.value = !!data.next
    if (slug.value && !groups.value.some((item) => item.organization.slug === slug.value)) {
      clearPrivate()
      slug.value = ''
    }
    if (!slug.value && groups.value[0]) {
      slug.value = groups.value[0].organization.slug
      await loadSites()
    }
  } catch (cause) {
    if (latest()) error.value = message(cause)
  } finally {
    if (latest()) loading.value = false
  }
}
async function loadSites(page = 1) {
  const request = ++sitesVersion
  const snapshot = context()
  clearSelection(busy.value)
  sitesLoading.value = true
  error.value = ''
  try {
    const data = await siteIntegrations(snapshot.slug, page)
    if (!current(snapshot) || request !== sitesVersion) return
    sites.value = data.results
    sitePage.value = page
    siteNext.value = !!data.next
  } catch (cause) {
    if (current(snapshot) && request === sitesVersion) {
      if (denied(cause)) return reconcileAccess()
      sites.value = []
      error.value = message(cause)
    }
  } finally {
    if (current(snapshot) && request === sitesVersion) sitesLoading.value = false
  }
}
function switchGroup() {
  groupsVersion++
  loading.value = false
  clearPrivate()
  void loadSites()
}
async function choose(id: string) {
  clearSelection()
  const request = ++detailVersion
  const snapshot = context()
  error.value = ''
  busy.value = true
  try {
    const data = await getSite(snapshot.slug, id)
    if (!current(snapshot) || request !== detailVersion) return
    selected.value = data
    await loadActivity()
  } catch (cause) {
    if (current(snapshot) && request === detailVersion) {
      if (denied(cause)) return reconcileAccess()
      error.value = message(cause)
    }
  } finally {
    if (current(snapshot) && request === detailVersion) busy.value = false
  }
}
async function loadActivity(page = 1) {
  if (!selected.value) return
  const snapshot = context(selected.value.id)
  const request = ++activityVersion
  activityLoading.value = true
  activityError.value = ''
  try {
    const data = await siteActivity(snapshot.slug, snapshot.id!, page)
    if (!current(snapshot) || request !== activityVersion) return
    activity.value = data.results
    activityPage.value = page
    activityNext.value = !!data.next
  } catch (cause) {
    if (current(snapshot) && request === activityVersion) {
      if (denied(cause)) return reconcileAccess()
      activityError.value = message(cause)
    }
  } finally {
    if (current(snapshot) && request === activityVersion) activityLoading.value = false
  }
}
function startMutation(id?: string) {
  const snapshot = context(id)
  const request = ++mutationVersion
  busy.value = true
  error.value = ''
  notice.value = ''
  return {
    snapshot,
    latest: () => current(snapshot) && request === mutationVersion,
  }
}
async function refreshSelected(snapshot: ReturnType<typeof context>, preserveError = false) {
  if (!snapshot.id || !current(snapshot)) return false
  try {
    const data = await getSite(snapshot.slug, snapshot.id)
    if (!current(snapshot)) return false
    selected.value = data
    await loadActivity()
    return current(snapshot)
  } catch (cause) {
    if (!current(snapshot)) return false
    if (denied(cause)) {
      await reconcileAccess()
      return false
    }
    if (!preserveError) error.value = message(cause)
    return false
  }
}
async function create() {
  if (!props.enabled || busy.value || !slug.value) return
  const { snapshot, latest } = startMutation()
  try {
    const data = await createSite(snapshot.slug, siteName.value.trim(), domain.value.trim())
    if (!latest()) return
    siteName.value = ''
    domain.value = ''
    await loadSites()
    if (!latest()) return
    await choose(data.id)
    if (!latest()) return
    notice.value = t(
      selected.value?.id === data.id
        ? 'Conexión creada. Añade el registro TXT para verificar tu dominio.'
        : 'La conexión se creó, pero no se pudo consultar. Revisa tu acceso antes de intentarlo de nuevo.',
    )
  } catch (cause) {
    if (latest()) error.value = message(cause)
  } finally {
    if (latest()) busy.value = false
  }
}
async function verify() {
  if (!selected.value || !props.enabled || busy.value) return
  const { snapshot, latest } = startMutation(selected.value.id)
  try {
    const data = await verifySite(snapshot.slug, snapshot.id!)
    if (!latest()) return
    selected.value = data
    notice.value =
      data.status === 'active'
        ? 'Dominio verificado por el servicio DNS.'
        : 'Consulta el estado de verificación del dominio.'
    await loadActivity()
  } catch (cause) {
    if (latest()) {
      error.value = message(cause)
      if (denied(cause)) await refreshSelected(snapshot, true)
    }
  } finally {
    if (latest()) busy.value = false
  }
}
function credentialInput(scopes?: SiteScope[]) {
  const selectedScopes = scopes || [
    ...(sync.value ? ['events:sync' as const] : []),
    ...(propose.value ? ['events:propose' as const] : []),
  ]
  if (!selectedScopes.length) throw new Error('Selecciona al menos un permiso para la credencial.')
  const days = Number(expires.value)
  if (!Number.isInteger(days) || days < 1 || days > 90)
    throw new Error('La duración debe ser entre uno y 90 días.')
  return { scopes: selectedScopes, expires_in_days: days }
}
async function issue() {
  if (!selected.value || !canIssue.value || busy.value) return
  const { snapshot, latest } = startMutation(selected.value.id)
  clearSecret()
  try {
    const input = credentialInput()
    const result = await issueCredential(snapshot.slug, snapshot.id!, input)
    if (!latest()) return
    if (props.enabled) secret.value = result.token
    notice.value = t(
      props.enabled
        ? 'Credencial emitida. Guarda el secreto mostrado una sola vez.'
        : 'La credencial se emitió, pero el intercambio se desactivó. Consulta o revócala si aún tienes acceso.',
    )
    await refreshSelected(snapshot)
    if (!latest() || !secret.value) return
    await nextTick()
    if (latest()) document.getElementById('site-secret')?.focus()
  } catch (cause) {
    if (latest()) {
      error.value = message(cause)
      if (denied(cause)) await refreshSelected(snapshot, true)
    }
  } finally {
    if (latest()) busy.value = false
  }
}
async function confirm() {
  if (!selected.value || !pending.value || busy.value) return
  const action = pending.value
  if (action.action === 'rotate' && !canIssue.value) {
    pending.value = null
    return
  }
  const { snapshot, latest } = startMutation(selected.value.id)
  dialogError.value = ''
  clearSecret()
  try {
    if (action.action === 'site') await revokeSite(snapshot.slug, snapshot.id!)
    else if (action.action === 'credential' && action.credential)
      await revokeCredential(snapshot.slug, snapshot.id!, action.credential.id)
    else if (action.action === 'rotate' && action.credential) {
      const result = await rotateCredential(
        snapshot.slug,
        snapshot.id!,
        action.credential.id,
        credentialInput(action.credential.scopes),
      )
      if (!latest()) return
      if (props.enabled) secret.value = result.token
    }
    if (!latest()) return
    pending.value = null
    notice.value = t(
      action.action === 'rotate'
        ? props.enabled
          ? 'Credencial rotada. La anterior ha sido revocada. Guarda el secreto mostrado una sola vez.'
          : 'La credencial se rotó, pero el intercambio se desactivó. Consulta o revoca la nueva si aún tienes acceso.'
        : 'Revocación registrada.',
    )
    if (action.action === 'site' && selected.value) {
      selected.value = {
        ...selected.value,
        status: 'revoked',
        credentials: selected.value.credentials.map((item) => ({
          ...item,
          revoked_at: item.revoked_at || new Date().toISOString(),
        })),
      }
    } else if (action.action === 'credential' && action.credential && selected.value) {
      selected.value = {
        ...selected.value,
        credentials: selected.value.credentials.map((item) =>
          item.id === action.credential?.id
            ? { ...item, revoked_at: new Date().toISOString() }
            : item,
        ),
      }
    }
    await refreshSelected(snapshot)
    if (!latest()) return
    await nextTick()
    if (latest())
      document.getElementById(secret.value ? 'site-secret' : 'connection-detail-title')?.focus()
  } catch (cause) {
    if (latest()) {
      dialogError.value = message(cause)
      if (denied(cause)) await refreshSelected(snapshot, true)
    }
  } finally {
    if (latest()) busy.value = false
  }
}
function ask(action: 'site' | 'credential' | 'rotate', credential?: SiteCredential) {
  if (busy.value || (action === 'rotate' && !canIssue.value)) return
  pending.value = { action, credential }
  dialogError.value = ''
}
async function copySecret() {
  if (!secret.value) return
  const value = secret.value
  const snapshot = context(selected.value?.id)
  try {
    await navigator.clipboard.writeText(value)
    if (!current(snapshot) || secret.value !== value) return
    copied.value = true
    copyError.value = false
  } catch {
    if (!current(snapshot) || secret.value !== value) return
    copyError.value = true
    document.getElementById('site-secret')?.focus()
  }
}
watch(
  () => props.userId,
  () => {
    groupsVersion++
    clearPrivate()
    groups.value = []
    slug.value = ''
    groupPage.value = 1
    groupNext.value = false
    void loadGroups()
  },
  { flush: 'sync' },
)
watch(
  () => props.enabled,
  (enabled) => {
    if (!enabled) {
      const hadSecret = !!secret.value
      clearSecret()
      if (hadSecret)
        notice.value = t(
          'El intercambio se desactivó. Consulta o revoca las credenciales emitidas si aún tienes acceso.',
        )
      if (pending.value?.action === 'rotate') pending.value = null
    }
  },
  { flush: 'sync' },
)
onMounted(() => void loadGroups())
onUnmounted(() => {
  alive = false
  contextVersion++
  groupsVersion++
  sitesVersion++
  detailVersion++
  activityVersion++
  mutationVersion++
  clearSecret()
})
</script>
<template>
  <section
    id="conectar-sitio"
    ref="panel"
    class="site-connection"
    aria-labelledby="connection-title"
  >
    <div class="site-connection__head">
      <p class="flow-kicker">Mi sitio y Radar</p>
      <span>{{ enabled ? 'Gestión por organización' : 'Intercambio desactivado' }}</span>
    </div>
    <h2 id="connection-title" ref="heading" tabindex="-1">Un catálogo que puede viajar</h2>
    <p>
      Muestra eventos aprobados con un widget. Para proponer información desde un servidor propio,
      administra una conexión de una organización verificada; cada cambio pasa por revisión.
    </p>
    <div class="site-connection__links">
      <a href="/widgets/">Configurar un widget público ↗</a
      ><a :href="backendPortal">Documentación de la API ↗</a>
    </div>
    <p v-if="!enabled" class="site-connection__note">
      La creación y el intercambio están desactivados. Las conexiones existentes se pueden consultar
      y revocar si tienes permiso.
    </p>
    <p role="status">{{ notice }}</p>
    <div v-if="error" role="alert">
      <p>{{ error }}</p>
      <button type="button" :disabled="loading || busy" @click="slug ? loadSites() : loadGroups()">
        Reintentar consulta de conexiones
      </button>
    </div>
    <RequestLoader v-if="loading" text="Consultando organizaciones administradas…" />
    <p v-else-if="!groups.length" class="site-connection__note">
      No administras una organización verificada en las páginas consultadas. Puedes seguir usando el
      widget público; la coordinación gestiona las organizaciones y sus permisos.
    </p>
    <button
      v-if="groupNext"
      type="button"
      :disabled="loading || busy"
      @click="loadGroups(groupPage + 1)"
    >
      Buscar más organizaciones administradas
    </button>
    <template v-if="groups.length">
      <label for="integration-organization">Organización administrada</label
      ><select
        id="integration-organization"
        v-model="slug"
        :disabled="busy || sitesLoading"
        @change="switchGroup"
      >
        <option v-for="group in groups" :key="group.id" :value="group.organization.slug">
          {{ group.organization.name }}
        </option>
      </select>
      <RequestLoader v-if="sitesLoading" text="Consultando conexiones…" />
      <ul v-else-if="sites.length" class="connection-list" role="list">
        <li v-for="site in sites" :key="site.id">
          <button
            type="button"
            :aria-pressed="selected?.id === site.id"
            :disabled="busy"
            @click="choose(site.id)"
          >
            <strong>{{ site.name }}</strong
            ><span>{{ site.domain }}</span
            ><small>{{ statuses[site.status] }}</small>
          </button>
        </li>
      </ul>
      <p v-else-if="!error" class="site-connection__note">
        Esta organización no tiene conexiones en esta página.
      </p>
      <nav
        v-if="sitePage > 1 || siteNext"
        class="connection-actions"
        aria-label="Páginas de conexiones"
      >
        <button
          type="button"
          :disabled="sitePage === 1 || sitesLoading || busy"
          @click="loadSites(sitePage - 1)"
        >
          Anterior</button
        ><span>Página {{ sitePage }}</span
        ><button
          type="button"
          :disabled="!siteNext || sitesLoading || busy"
          @click="loadSites(sitePage + 1)"
        >
          Siguiente
        </button>
      </nav>
      <form v-if="enabled" class="connection-form" @submit.prevent="create">
        <h3>Conectar un sitio</h3>
        <label for="integration-name">Nombre de la conexión</label
        ><input
          id="integration-name"
          v-model="siteName"
          maxlength="120"
          required
          autocomplete="off"
        /><label for="integration-domain">Dominio del sitio</label
        ><input
          id="integration-domain"
          v-model="domain"
          maxlength="253"
          required
          autocomplete="off"
          autocapitalize="none"
          spellcheck="false"
          aria-describedby="integration-domain-help"
        />
        <p id="integration-domain-help" class="site-connection__note">
          Sólo el dominio público, sin https://, puerto ni ruta. Debes poder añadir un registro DNS
          TXT.
        </p>
        <button type="submit" :disabled="busy">Crear conexión pendiente</button>
      </form>
      <section v-if="selected" class="connection-detail" aria-labelledby="connection-detail-title">
        <div class="site-connection__head">
          <h3 id="connection-detail-title" tabindex="-1">{{ selected.name }}</h3>
          <span>{{ statuses[selected.status] }}</span>
        </div>
        <p>{{ selected.domain }}</p>
        <dl>
          <div>
            <dt>Última verificación</dt>
            <dd>{{ date(selected.verified_at) }}</dd>
          </div>
          <div>
            <dt>Última actividad registrada</dt>
            <dd>{{ date(selected.last_exchange_at) }}</dd>
          </div>
          <div v-if="selected.last_result">
            <dt>Último resultado</dt>
            <dd>{{ exchangeLabel(selected.last_result) }}</dd>
          </div>
        </dl>
        <div v-if="selected.status !== 'revoked'" class="connection-dns">
          <h4>Verificar control del dominio</h4>
          <p>
            Añade este registro en tu proveedor DNS y después comprueba la verificación. Radar no
            modifica tu DNS.
          </p>
          <dl>
            <div>
              <dt>Tipo</dt>
              <dd>{{ selected.dns_record.type }}</dd>
            </div>
            <div>
              <dt>Nombre</dt>
              <dd>
                <code>{{ selected.dns_record.name }}</code>
              </dd>
            </div>
            <div>
              <dt>Valor</dt>
              <dd>
                <code>{{ selected.dns_record.value }}</code>
              </dd>
            </div>
          </dl>
          <button v-if="enabled" type="button" :disabled="busy" @click="verify">
            Comprobar registro DNS
          </button>
        </div>
        <form v-if="canIssue" class="connection-form" @submit.prevent="issue">
          <h4>Credencial para tu servidor</h4>
          <p>
            No la incluyas en JavaScript público, VITE_*, widgets ni almacenamiento del navegador.
          </p>
          <label class="connection-check"
            ><input v-model="sync" type="checkbox" />Consultar cambios y retiradas de mis
            eventos</label
          ><label class="connection-check"
            ><input v-model="propose" type="checkbox" />Enviar propuestas de eventos a
            revisión</label
          ><label for="integration-expiry">Vigencia en días, de 1 a 90</label
          ><input
            id="integration-expiry"
            v-model.number="expires"
            type="number"
            min="1"
            max="90"
            required
          /><button type="submit" :disabled="busy">Emitir credencial</button>
        </form>
        <div
          v-if="secret"
          class="connection-secret"
          role="region"
          aria-label="Credencial mostrada una sola vez"
        >
          <h4>Guárdala en tu servidor</h4>
          <p>
            Este secreto sólo aparece una vez. Al cerrar esta vista se elimina de su memoria; si lo
            pierdes, rota o emite otra credencial.
          </p>
          <label for="site-secret">Credencial de servidor</label
          ><input
            id="site-secret"
            :type="reveal ? 'text' : 'password'"
            :value="secret"
            readonly
            autocomplete="off"
            spellcheck="false"
            @focus="($event.target as HTMLInputElement).select()"
          />
          <div class="connection-actions">
            <button type="button" @click="reveal = !reveal">
              {{ reveal ? 'Ocultar credencial' : 'Mostrar credencial' }}</button
            ><button type="button" @click="copySecret">
              {{ copied ? 'Credencial copiada' : 'Copiar credencial' }}</button
            ><button type="button" @click="hideSecret">Cerrar este secreto</button>
          </div>
          <p v-if="copyError" role="status">
            No se pudo copiar. El campo está seleccionado: cópialo manualmente.
          </p>
        </div>
        <h4>Credenciales emitidas</h4>
        <p v-if="!selected.credentials.length">No hay credenciales emitidas para esta conexión.</p>
        <ul v-else class="connection-credentials" role="list">
          <li v-for="credential in selected.credentials" :key="credential.id">
            <strong>{{ credential.prefix }}…</strong
            ><span
              >{{ credential.revoked_at ? 'Revocada' : 'Emitida' }} · vence
              {{ date(credential.expires_at) }}</span
            ><small>{{ credential.scopes.join(' · ') }}</small>
            <div
              v-if="!credential.revoked_at && selected.status !== 'revoked'"
              class="connection-actions"
            >
              <button
                v-if="canIssue"
                type="button"
                :disabled="busy"
                @click="ask('rotate', credential)"
              >
                Rotar credencial</button
              ><button type="button" :disabled="busy" @click="ask('credential', credential)">
                Revocar credencial
              </button>
            </div>
          </li>
        </ul>
        <details class="connection-activity">
          <summary>Actividad de la conexión</summary>
          <RequestLoader v-if="activityLoading" text="Consultando actividad…" />
          <div v-else-if="activityError" role="alert">
            <p>{{ activityError }}</p>
            <button type="button" @click="loadActivity(activityPage)">Reintentar actividad</button>
          </div>
          <ul v-else-if="activity.length" role="list">
            <li v-for="item in activity" :key="item.id">
              <time :datetime="item.created_at">{{ date(item.created_at) }}</time
              ><strong>{{ exchangeLabel(item.operation) }}</strong
              ><span v-if="item.origin_id">{{ item.origin_id }}</span
              ><span>{{ exchangeLabel(item.result) }}</span>
            </li>
          </ul>
          <p v-else>No se ha registrado actividad.</p>
          <nav
            v-if="activityPage > 1 || activityNext"
            class="connection-actions"
            aria-label="Páginas de actividad"
          >
            <button
              type="button"
              :disabled="activityPage === 1 || activityLoading"
              @click="loadActivity(activityPage - 1)"
            >
              Anterior</button
            ><span>Página {{ activityPage }}</span
            ><button
              type="button"
              :disabled="!activityNext || activityLoading"
              @click="loadActivity(activityPage + 1)"
            >
              Siguiente
            </button>
          </nav>
        </details>
        <button
          v-if="selected.status !== 'revoked'"
          type="button"
          :disabled="busy"
          @click="ask('site')"
        >
          Revocar conexión
        </button>
      </section>
    </template>
    <ConfirmAction
      :open="!!pending"
      :title="
        pending?.action === 'rotate'
          ? 'Rotar credencial'
          : pending?.action === 'site'
            ? 'Revocar conexión'
            : 'Revocar credencial'
      "
      :description="
        pending?.action === 'rotate'
          ? 'La credencial anterior dejará de funcionar inmediatamente. Conserva los permisos y usa la vigencia indicada en este panel.'
          : pending?.action === 'site'
            ? 'Se detendrá el intercambio y se revocarán todas sus credenciales. El historial se conserva.'
            : 'El servidor que use esta credencial perderá acceso. El historial se conserva.'
      "
      :action="pending?.action === 'rotate' ? 'Confirmar rotación' : 'Confirmar revocación'"
      :busy="busy"
      @cancel="pending = null"
      @confirm="confirm"
      ><p v-if="dialogError" role="alert">{{ dialogError }}</p></ConfirmAction
    >
  </section>
</template>
<style scoped>
.site-connection {
  scroll-margin-top: 1rem;
  margin-top: 2rem;
  padding: clamp(1rem, 3vw, 1.5rem);
  border: 1px solid var(--line);
  border-radius: 1.3rem;
  background: var(--canvas);
}
.site-connection__head {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: center;
  justify-content: space-between;
}
.site-connection__head > span {
  padding: 0.4rem 0.65rem;
  border: 1px solid var(--line-strong);
  border-radius: 2rem;
  font-size: 0.75rem;
  color: var(--accent-ink);
}
.site-connection h2 {
  font: 600 clamp(1.3rem, 3vw, 1.8rem)/1.3 var(--display);
  letter-spacing: -0.04em;
}
.site-connection p {
  color: var(--text-soft);
  font-size: 0.9rem;
  line-height: 1.65;
}
.site-connection ol {
  list-style: none;
  padding: 0;
  margin: 1.5rem 0;
  display: grid;
  gap: 1rem;
}
.site-connection li {
  display: flex;
  gap: 1rem;
  padding-top: 1rem;
  border-top: 1px solid var(--line);
}
.site-connection li > span {
  display: grid;
  place-items: center;
  flex: none;
  width: 2.5rem;
  height: 2.5rem;
  border-radius: 0.7rem;
  color: var(--ink);
  background: var(--coral);
  font-size: 1.2rem;
}
.site-connection a {
  color: var(--accent-ink);
  font-size: 0.85rem;
  text-underline-offset: 0.2rem;
}
.site-connection .site-connection__note {
  font-size: 0.75rem;
}
</style>

<style scoped>
.site-connection {
  scroll-margin-top: 7rem;
}
.site-connection__links,
.connection-actions {
  display: flex;
  gap: 0.75rem;
  align-items: center;
  flex-wrap: wrap;
}
.site-connection button,
.site-connection input,
.site-connection select {
  min-height: 44px;
  border: 1px solid var(--line-strong);
  border-radius: 0.7rem;
  padding: 0.65rem 0.85rem;
  color: var(--text);
  background: var(--surface);
  font: inherit;
}
.site-connection button {
  font-size: 0.8rem;
}
.site-connection label {
  display: block;
  margin-top: 1rem;
  margin-bottom: 0.5rem;
  font-size: 0.85rem;
}
.site-connection select,
.site-connection input {
  width: 100%;
  min-width: 0;
}
.site-connection h3 {
  font: 600 1.25rem/1.4 var(--display);
  margin: 0;
}
.site-connection h4 {
  font: 600 1.05rem/1.4 var(--display);
  margin: 1.5rem 0 0.7rem;
}
.connection-list,
.connection-credentials {
  list-style: none;
  margin: 1.25rem 0;
  padding: 0;
  display: grid;
  gap: 0.75rem;
}
.connection-list > li {
  display: block;
  padding: 0;
  border: 0;
}
.connection-list button {
  display: grid;
  gap: 0.3rem;
  width: 100%;
  text-align: start;
}
.connection-list button[aria-pressed='true'] {
  border-color: var(--accent-ink);
  box-shadow: inset 0 0 0 1px var(--accent-ink);
}
.connection-list span,
.connection-credentials span,
.connection-list small,
.connection-credentials small {
  font-size: 0.8rem;
  color: var(--text-soft);
  overflow-wrap: anywhere;
}
.connection-form {
  display: grid;
  gap: 0.5rem;
  margin-top: 1.5rem;
  padding-top: 1.5rem;
  border-top: 1px solid var(--line);
}
.connection-form > button {
  justify-self: start;
}
.connection-form p {
  margin: 0.2rem 0 0.7rem;
}
.site-connection .connection-check {
  display: flex;
  align-items: start;
  gap: 0.7rem;
  line-height: 1.6;
  margin: 0.5rem 0;
}
.connection-check input {
  width: 18px;
  min-height: 18px;
  height: 18px;
  flex: none;
  margin-top: 0.2rem;
  padding: 0;
  accent-color: var(--accent-ink);
}
.connection-detail {
  margin-top: 2rem;
  padding: clamp(1rem, 2vw, 1.5rem);
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 1rem;
  min-width: 0;
}
.connection-detail dl {
  font-size: 0.8rem;
  line-height: 1.7;
  margin: 1rem 0;
}
.connection-detail dl > div {
  padding: 0.7rem 0;
  border-top: 1px solid var(--line);
}
.connection-detail dt {
  color: var(--text-soft);
}
.connection-detail dd {
  margin: 0.2rem 0 0;
  overflow-wrap: anywhere;
}
.connection-detail code {
  font-size: 0.8rem;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}
.connection-secret {
  border: 2px solid var(--accent-ink);
  border-radius: 1rem;
  padding: 1rem;
  margin: 1.5rem 0;
}
.connection-secret .connection-actions {
  margin-top: 1rem;
}
.site-connection .connection-credentials > li {
  display: grid;
  gap: 0.4rem;
}
.site-connection .connection-credentials > li > span {
  display: inline;
  width: auto;
  height: auto;
  min-height: 0;
  padding: 0;
  border-radius: 0;
  color: var(--text-soft);
  background: transparent;
}
.connection-activity {
  margin-block: 1.5rem;
}
.connection-activity summary {
  min-height: 44px;
  cursor: pointer;
  padding: 0.7rem 0;
}
.site-connection .connection-activity li {
  display: grid;
  gap: 0.3rem;
  font-size: 0.8rem;
  overflow-wrap: anywhere;
}
.connection-activity ul {
  list-style: none;
  padding: 0;
}
.connection-activity strong {
  font-size: 0.85rem;
}
.site-connection button:disabled {
  opacity: 0.6;
  cursor: default;
}
</style>
