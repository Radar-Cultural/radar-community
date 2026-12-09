<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { t, language } from '../i18n'
import { invitationLink } from '../api/invitationLink'
import { RadarApiError } from '../api/radar'
import {
  ownOrganizations,
  organizationMembers,
  organizationInvitations,
  inviteMember,
  acceptInvitation,
  revokeInvitation,
  changeMember,
  leaveOrganization,
  type Membership,
  type Invitation,
  type TeamInvitation,
} from '../api/teams'
import RequestLoader from './RequestLoader.vue'
import ConfirmAction from './ConfirmAction.vue'
const props = defineProps<{
  enabled: boolean
  userId: string
  emailEnabled?: boolean
  invitationToken?: string
}>()
const emit = defineEmits<{ clearInvitation: [] }>()
const panel = ref<HTMLElement | null>(null)
const heading = ref<HTMLElement | null>(null)
const teams = ref<Membership[]>([]),
  loading = ref(true),
  saving = ref(false),
  error = ref(''),
  notice = ref(''),
  page = ref(1),
  hasNext = ref(false)
const selected = ref<Membership | null>(null),
  members = ref<Membership[]>([]),
  membersPage = ref(1),
  membersNext = ref(false),
  membersLoading = ref(false)
const invitations = ref<TeamInvitation[]>([]),
  invitationsPage = ref(1),
  invitationsNext = ref(false),
  invitationsLoading = ref(false),
  invitationsError = ref('')
const email = ref(''),
  role = ref<'admin' | 'editor'>('editor'),
  delivery = ref<'manual' | 'email'>('manual'),
  token = ref(''),
  issued = ref<Invitation | null>(null),
  copyError = ref(false)
const action = ref<{
  kind: 'promote' | 'demote' | 'revoke' | 'leave' | 'invitation'
  member?: Membership
  invitation?: TeamInvitation
} | null>(null)
const issuedLink = computed(() =>
  issued.value ? invitationLink(location.origin, issued.value.token) : '',
)
const deliveryLabels = {
  manual: 'Enlace manual',
  queued: 'Correo en cola',
  processing: 'Procesando correo',
  accepted: 'Admitido por el proveedor; recepción no confirmada',
  failed: 'No se pudo enviar el correo',
  cancelled: 'Envío cancelado',
}
const stateLabels = {
  pending: 'Pendiente',
  accepted: 'Aceptada',
  expired: 'Caducada',
  revoked: 'Revocada',
}
const date = (value: string) =>
  new Intl.DateTimeFormat(language.value, { dateStyle: 'medium', timeStyle: 'short' }).format(
    new Date(value),
  )
let alive = true
let contextVersion = 0
let teamsVersion = 0
let membersVersion = 0
let invitationsVersion = 0
let mutationVersion = 0
let mutationFocus: HTMLElement | null = null
function context() {
  return { version: contextVersion, user: props.userId, id: selected.value?.id }
}
function current(snapshot: ReturnType<typeof context>) {
  return (
    alive &&
    snapshot.user === props.userId &&
    snapshot.version === contextVersion &&
    snapshot.id === selected.value?.id
  )
}
function denied(cause: unknown) {
  return cause instanceof RadarApiError && [401, 403, 404].includes(cause.status)
}
watch(
  () => props.invitationToken,
  (value) => {
    token.value = value || ''
  },
  { immediate: true },
)
function message(cause: unknown) {
  return cause instanceof Error ? cause.message : t('No se pudo completar. Vuelve a intentar.')
}
function clearCode() {
  issued.value = null
  copyError.value = false
}
async function restoreContextFocus(previous: HTMLElement) {
  await nextTick()
  const dialog = previous.closest('dialog')
  // Native dialog focus restoration can finish after Vue's render tick.
  if (dialog?.open)
    await new Promise<void>((resolve) =>
      dialog.addEventListener('close', () => resolve(), { once: true }),
    )
  if (!alive || !heading.value?.isConnected) return
  const focused = document.activeElement
  const removed = !previous.isConnected || !!previous.closest('dialog:not([open])')
  if (removed && (focused === previous || focused === document.body || !focused?.isConnected))
    heading.value.focus()
}
function selectTeam(team: Membership | null) {
  const focused = document.activeElement
  // Disabling a submitting button can move native focus to body before a response.
  const previous = focused === document.body ? mutationFocus : focused
  const restore =
    previous instanceof HTMLElement &&
    panel.value?.contains(previous) &&
    previous.closest('.team-management, dialog')
  contextVersion++
  membersVersion++
  invitationsVersion++
  selected.value = team
  clearCode()
  email.value = ''
  role.value = 'editor'
  delivery.value = 'manual'
  action.value = null
  notice.value = ''
  members.value = []
  membersPage.value = 1
  membersNext.value = false
  membersLoading.value = false
  invitations.value = []
  invitationsPage.value = 1
  invitationsNext.value = false
  invitationsLoading.value = false
  invitationsError.value = ''
  // Schedule after mutations so nextTick awaits the render that removes the control.
  if (restore && previous instanceof HTMLElement) void restoreContextFocus(previous)
}
function closeTeam() {
  selectTeam(null)
}
function sameAccess(a: Membership, b: Membership) {
  return (
    a.id === b.id &&
    a.user_id === b.user_id &&
    a.role === b.role &&
    a.active === b.active &&
    a.organization.id === b.organization.id &&
    a.organization.slug === b.organization.slug &&
    a.organization.verified === b.organization.verified
  )
}
async function load(next = page.value) {
  const request = ++teamsVersion
  const user = props.userId
  const latest = () => alive && user === props.userId && request === teamsVersion
  const focused = document.activeElement
  loading.value = true
  error.value = ''
  if (
    focused instanceof HTMLElement &&
    panel.value?.contains(focused) &&
    focused.closest('.team-list, .team-actions')
  )
    void restoreContextFocus(focused)
  try {
    const result = await ownOrganizations(next)
    if (!latest()) return
    teams.value = result.results
    page.value = next
    hasNext.value = !!result.next
    if (selected.value) {
      const membership = result.results.find((m) => m.id === selected.value?.id) || null
      if (!membership || !sameAccess(selected.value, membership)) selectTeam(membership)
      else selected.value = membership
    }
  } catch (cause) {
    if (!latest()) return
    if (denied(cause)) {
      teams.value = []
      hasNext.value = false
      closeTeam()
    }
    error.value = message(cause)
  } finally {
    if (latest()) loading.value = false
  }
}
defineExpose({ reload: () => load(1) })
async function reconcileAccess(snapshot: ReturnType<typeof context>) {
  if (!current(snapshot)) return
  // A denied administrative read is authoritative. Do not retain its private state
  // while reloading memberships; another administrator may have changed our access.
  closeTeam()
  const cleared = context()
  await load(1)
  if (current(cleared))
    notice.value = t('Tu acceso al equipo cambió. Consulta tus equipos para continuar.')
}
async function loadInvitations(next = 1) {
  const team = selected.value
  if (!team || team.role !== 'admin') return
  const snapshot = context()
  const request = ++invitationsVersion
  const latest = () => current(snapshot) && request === invitationsVersion
  invitationsLoading.value = true
  invitationsError.value = ''
  try {
    const result = await organizationInvitations(team.organization.slug, next)
    if (!latest()) return
    invitations.value = result.results
    invitationsPage.value = next
    invitationsNext.value = !!result.next
  } catch (cause) {
    if (!latest()) return
    if (denied(cause)) await reconcileAccess(snapshot)
    else invitationsError.value = message(cause)
  } finally {
    if (latest()) invitationsLoading.value = false
  }
}
async function showMembers(team: Membership, next = 1) {
  if (!selected.value || !sameAccess(selected.value, team)) selectTeam(team)
  else selected.value = team
  error.value = ''
  if (team.role !== 'admin') return
  const snapshot = context()
  const request = ++membersVersion
  const latest = () => current(snapshot) && request === membersVersion
  membersLoading.value = true
  const invitationsRequest = loadInvitations()
  try {
    const result = await organizationMembers(team.organization.slug, next)
    if (!latest()) return
    members.value = result.results
    membersPage.value = next
    membersNext.value = !!result.next
  } catch (cause) {
    if (!latest()) return
    if (denied(cause)) await reconcileAccess(snapshot)
    else {
      error.value = message(cause)
      members.value = []
    }
  } finally {
    if (latest()) membersLoading.value = false
  }
  await invitationsRequest
}
function startMutation() {
  const focused = document.activeElement
  mutationFocus = focused instanceof HTMLElement && panel.value?.contains(focused) ? focused : null
  const request = ++mutationVersion
  const user = props.userId
  saving.value = true
  error.value = ''
  notice.value = ''
  return () => alive && user === props.userId && request === mutationVersion
}
async function invite() {
  const team = selected.value
  if (saving.value || !props.enabled || !team?.organization.verified || team.role !== 'admin')
    return
  const snapshot = context()
  const latest = startMutation()
  try {
    const invitation = await inviteMember(
      team.organization.slug,
      email.value.trim(),
      role.value,
      props.emailEnabled ? delivery.value : 'manual',
    )
    if (!latest() || !current(snapshot)) return
    issued.value = invitation
    email.value = ''
    copyError.value = false
    await loadInvitations()
  } catch (cause) {
    if (latest() && current(snapshot)) error.value = message(cause)
  } finally {
    if (latest()) {
      saving.value = false
      mutationFocus = null
    }
  }
}
function discardToken() {
  token.value = ''
  emit('clearInvitation')
}
async function accept() {
  if (saving.value || !props.enabled) return
  const latest = startMutation()
  const code = token.value
  try {
    await acceptInvitation(code)
    if (!latest()) return
    discardToken()
    await load(1)
    if (latest()) notice.value = t('Invitación aceptada. Tu equipo ya aparece aquí.')
  } catch (cause) {
    if (latest()) error.value = message(cause)
  } finally {
    if (latest()) {
      saving.value = false
      mutationFocus = null
    }
  }
}
async function copy() {
  const invitation = issued.value
  if (!invitation) return
  const snapshot = context()
  const latest = () => current(snapshot) && issued.value === invitation
  try {
    await navigator.clipboard.writeText(issuedLink.value)
    if (!latest()) return
    notice.value = t('Enlace copiado. Compártelo sólo con la persona invitada.')
    copyError.value = false
  } catch {
    if (latest()) copyError.value = true
  }
}
async function confirm() {
  const pending = action.value
  const team = selected.value
  if (saving.value || !pending || !team) return
  const snapshot = context()
  const latest = startMutation()
  const relevant = () => latest() && current(snapshot)
  try {
    if (pending.kind === 'leave') {
      await leaveOrganization(team.organization.slug)
      if (!relevant()) return
      closeTeam()
      const cleared = context()
      await load(1)
      if (latest() && current(cleared)) notice.value = t('Has salido de la organización.')
    } else if (pending.kind === 'invitation' && pending.invitation) {
      await revokeInvitation(team.organization.slug, pending.invitation.id)
      if (!relevant()) return
      if (issued.value?.id === pending.invitation.id) clearCode()
      await loadInvitations(invitationsPage.value)
      if (relevant()) notice.value = t('Invitación revocada.')
    } else if (pending.member && pending.kind !== 'invitation') {
      const changed = await changeMember(team.organization.slug, pending.member.id, pending.kind)
      if (!relevant()) return
      if (changed.user_id === props.userId) {
        closeTeam()
        await load(1)
      } else await showMembers(team, membersPage.value)
      if (relevant()) notice.value = t('Se actualizó el acceso del integrante.')
    }
  } catch (cause) {
    if (relevant()) error.value = message(cause)
  } finally {
    if (latest()) {
      saving.value = false
      mutationFocus = null
      if (action.value === pending) action.value = null
    }
  }
}
function actionTitle() {
  if (action.value?.kind === 'leave') return t('Salir de esta organización')
  if (action.value?.kind === 'invitation') return t('Revocar esta invitación')
  return action.value?.kind === 'promote'
    ? t('Dar administración')
    : action.value?.kind === 'demote'
      ? t('Cambiar a editor')
      : t('Revocar acceso')
}
watch(
  () => props.userId,
  () => {
    mutationVersion++
    mutationFocus = null
    teamsVersion++
    saving.value = false
    closeTeam()
    teams.value = []
    page.value = 1
    hasNext.value = false
    token.value = props.invitationToken || ''
    void load(1)
  },
  { flush: 'sync' },
)
onMounted(() => void load())
onUnmounted(() => {
  alive = false
  contextVersion++
  mutationVersion++
  mutationFocus = null
  teamsVersion++
  clearCode()
  token.value = ''
})
</script>

<template>
  <section id="equipos" ref="panel" class="team-panel" aria-labelledby="teams-title">
    <div class="team-panel__heading">
      <div>
        <p class="flow-kicker">{{ t('Trabajar en comunidad') }}</p>
        <h2 id="teams-title" ref="heading" tabindex="-1">{{ t('Equipos y organizaciones') }}</h2>
      </div>
      <span aria-hidden="true">↗</span>
    </div>
    <p>
      {{
        t(
          'Colabora con tu cuenta personal. Tu membresía permite preparar borradores de una organización; la publicación requiere revisión editorial.',
        )
      }}
    </p>
    <RequestLoader v-if="loading" :text="t('Consultando tus equipos…')" />
    <template v-else>
      <ul v-if="teams.length" class="team-list">
        <li v-for="team in teams" :key="team.id">
          <div>
            <strong>{{ team.organization.name }}</strong
            ><span
              >{{ t(team.role === 'admin' ? 'Administración' : 'Edición') }} ·
              {{
                t(team.organization.verified ? 'Organización verificada' : 'Verificación pendiente')
              }}</span
            >
          </div>
          <button type="button" :disabled="saving" @click="showMembers(team)">
            {{ t(team.role === 'admin' ? 'Gestionar equipo' : 'Ver mi membresía') }} ↗
          </button>
        </li>
      </ul>
      <p v-else-if="!error" class="team-panel__empty">
        {{
          t(
            'Todavía no perteneces a un equipo. La coordinación de Radar crea y verifica las organizaciones; después pueden invitarte.',
          )
        }}
      </p>
      <div v-if="page > 1 || hasNext" class="team-actions">
        <button type="button" :disabled="page === 1 || saving" @click="load(page - 1)">
          {{ t('Anterior') }}</button
        ><span>{{ t('Página') }} {{ page }}</span
        ><button type="button" :disabled="!hasNext || saving" @click="load(page + 1)">
          {{ t('Siguiente') }}
        </button>
      </div>
    </template>
    <p v-if="!enabled" class="flow-note">
      {{
        t(
          'Las nuevas contribuciones están pausadas. Puedes consultar tus equipos, revocar accesos y salir, conservando un administrador.',
        )
      }}
    </p>
    <details v-if="enabled" class="team-accept" :open="!!invitationToken">
      <summary>{{ t('Tengo una invitación') }}</summary>
      <form class="flow-form" @submit.prevent="accept">
        <label for="team-invitation"
          >{{ t('Código de invitación')
          }}<input
            id="team-invitation"
            v-model="token"
            :disabled="saving"
            type="password"
            autocomplete="off"
            minlength="32"
            maxlength="128"
            required
            spellcheck="false"
        /></label>
        <p class="flow-note">
          {{
            t(
              'Usa la cuenta del correo destinatario. El código sólo se conserva en esta pantalla; la aceptación es explícita.',
            )
          }}
        </p>
        <div class="team-actions">
          <button class="flow-button" type="submit" :disabled="saving">
            {{ t('Aceptar invitación') }}</button
          ><button v-if="token" type="button" :disabled="saving" @click="discardToken">
            {{ t('Descartar invitación de esta pantalla') }}
          </button>
        </div>
      </form>
    </details>
    <div v-if="selected" class="team-management">
      <div class="team-panel__heading">
        <h3>{{ selected.organization.name }}</h3>
        <button type="button" :disabled="saving" @click="closeTeam">
          {{ t('Cerrar gestión del equipo') }}
        </button>
      </div>
      <template v-if="selected.role === 'admin'">
        <RequestLoader v-if="membersLoading" :text="t('Consultando integrantes…')" />
        <ul v-else class="team-members">
          <li v-for="member in members" :key="member.id">
            <div>
              <strong>{{ member.public_name }}</strong
              ><span
                >{{
                  t(
                    !member.active
                      ? 'Acceso revocado'
                      : member.role === 'admin'
                        ? 'Administración'
                        : 'Edición',
                  )
                }}{{ member.user_id === userId ? ` · ${t('Tú')}` : '' }}</span
              >
            </div>
            <div v-if="member.active && member.user_id !== userId" class="team-actions">
              <button
                v-if="enabled"
                type="button"
                :disabled="saving"
                @click="action = { kind: member.role === 'admin' ? 'demote' : 'promote', member }"
              >
                {{ t(member.role === 'admin' ? 'Cambiar a editor' : 'Dar administración') }}</button
              ><button
                type="button"
                :disabled="saving"
                @click="action = { kind: 'revoke', member }"
              >
                {{ t('Revocar acceso') }}
              </button>
            </div>
          </li>
        </ul>
        <div v-if="membersPage > 1 || membersNext" class="team-actions">
          <button
            type="button"
            :disabled="membersPage === 1 || saving"
            @click="showMembers(selected, membersPage - 1)"
          >
            {{ t('Integrantes anteriores') }}</button
          ><button
            type="button"
            :disabled="!membersNext || saving"
            @click="showMembers(selected, membersPage + 1)"
          >
            {{ t('Más integrantes') }}
          </button>
        </div>
        <form
          v-if="enabled && selected.organization.verified && !issued"
          class="flow-form team-invite"
          @submit.prevent="invite"
        >
          <h3>{{ t('Invitar a una persona') }}</h3>
          <label for="team-email"
            >{{ t('Correo de la persona')
            }}<input
              id="team-email"
              v-model="email"
              :disabled="saving"
              type="email"
              autocomplete="off"
              required
              maxlength="254"
          /></label>
          <label for="team-role"
            >{{ t('Rol')
            }}<select id="team-role" v-model="role" :disabled="saving">
              <option value="editor">{{ t('Edición de borradores') }}</option>
              <option value="admin">{{ t('Administración del equipo') }}</option>
            </select></label
          >
          <label v-if="emailEnabled" for="team-delivery"
            >{{ t('Entrega de invitación')
            }}<select id="team-delivery" v-model="delivery" :disabled="saving">
              <option value="manual">{{ t('Compartir enlace privado') }}</option>
              <option value="email">{{ t('Solicitar envío por correo') }}</option>
            </select></label
          >
          <p v-else class="flow-note">
            {{ t('El correo automático no está disponible. Podrás compartir un enlace privado.') }}
          </p>
          <p class="flow-note">
            {{
              t(
                'Administración permite invitar y gestionar integrantes. No concede permiso editorial para publicar eventos.',
              )
            }}
          </p>
          <button class="flow-button" type="submit" :disabled="saving">
            {{ t('Crear invitación') }}
          </button>
        </form>
        <div v-if="issued" class="team-issued">
          <h3>{{ t('Invitación preparada') }}</h3>
          <p>
            {{
              t(
                issued.delivery_status === 'queued'
                  ? 'Correo en cola; todavía no se confirma su recepción. También puedes compartir el enlace privado.'
                  : 'Comparte el enlace por un canal privado. No se envió ningún correo.',
              )
            }}
          </p>
          <p>{{ t('Caduca:') }} {{ date(issued.expires_at) }}</p>
          <button type="button" @click="copy">{{ t('Copiar enlace de invitación') }}</button>
          <label v-if="copyError" for="team-code"
            >{{ t('Copia el enlace manualmente')
            }}<input
              id="team-code"
              :value="issuedLink"
              readonly
              @focus="($event.target as HTMLInputElement).select()"
          /></label>
          <div class="team-actions">
            <button type="button" @click="clearCode">{{ t('Cerrar este enlace') }}</button>
          </div>
        </div>
        <h3>{{ t('Invitaciones del equipo') }}</h3>
        <p class="flow-note">
          {{
            t(
              'Sólo la administración ve estos correos. La admisión del proveedor no confirma recepción en el buzón.',
            )
          }}
        </p>
        <RequestLoader v-if="invitationsLoading" :text="t('Consultando invitaciones…')" />
        <p v-else-if="invitationsError" class="flow-error" role="alert">
          {{ invitationsError }}
          <button type="button" @click="loadInvitations(invitationsPage)">
            {{ t('Reintentar') }}
          </button>
        </p>
        <ul v-else-if="invitations.length" class="team-members">
          <li v-for="invitation in invitations" :key="invitation.id">
            <div>
              <strong>{{ invitation.email }}</strong
              ><span
                >{{ t(invitation.role === 'admin' ? 'Administración' : 'Edición') }} ·
                {{ t(stateLabels[invitation.state]) }}</span
              ><span
                >{{ t(deliveryLabels[invitation.delivery_status]) }} ·
                {{ date(invitation.expires_at) }}</span
              >
            </div>
            <button
              v-if="invitation.state === 'pending'"
              type="button"
              :disabled="saving"
              @click="action = { kind: 'invitation', invitation }"
            >
              {{ t('Revocar esta invitación') }}
            </button>
          </li>
        </ul>
        <p v-else>{{ t('No hay invitaciones para mostrar.') }}</p>
        <div v-if="invitationsPage > 1 || invitationsNext" class="team-actions">
          <button
            type="button"
            :disabled="invitationsPage === 1 || saving"
            @click="loadInvitations(invitationsPage - 1)"
          >
            {{ t('Invitaciones anteriores') }}</button
          ><span>{{ t('Página') }} {{ invitationsPage }}</span
          ><button
            type="button"
            :disabled="!invitationsNext || saving"
            @click="loadInvitations(invitationsPage + 1)"
          >
            {{ t('Más invitaciones') }}
          </button>
        </div>
      </template>
      <a v-if="enabled && selected.organization.verified" href="/publicar/"
        >{{ t('Preparar un borrador') }} ↗</a
      >
      <button
        class="team-leave"
        type="button"
        :disabled="saving"
        @click="action = { kind: 'leave' }"
      >
        {{ t('Salir de esta organización') }}
      </button>
      <p class="flow-note">
        {{
          t(
            'Para salir como último administrador, da primero ese rol a otra persona. El servidor protege la continuidad del equipo.',
          )
        }}
      </p>
    </div>
    <p v-if="error" class="flow-error" role="alert">
      {{ error }}
      <button type="button" @click="load()">{{ t('Volver a consultar equipos') }}</button>
    </p>
    <p v-if="notice" class="flow-status" role="status">{{ notice }}</p>
    <ConfirmAction
      :open="!!action"
      :title="actionTitle()"
      :description="`${action?.invitation?.email || action?.member?.public_name || selected?.organization.name || ''}. ${t('Se modificará el acceso al equipo. La publicación editorial conserva sus permisos propios.')}`"
      :action="t('Confirmar')"
      :busy="saving"
      @confirm="confirm"
      @cancel="action = null"
    />
  </section>
</template>
<style scoped>
.team-panel {
  scroll-margin-top: 7rem;
  min-width: 0;
}
.team-panel__heading {
  display: flex;
  justify-content: space-between;
  align-items: start;
  gap: 1.5rem;
}
.team-panel__heading > span {
  font-size: 3rem;
  color: var(--accent-ink);
}
h2 {
  font: 600 clamp(1.6rem, 3vw, 2.4rem)/1.2 var(--display);
  letter-spacing: -0.04em;
  margin: 0;
}
h3 {
  font: 600 1.2rem/1.4 var(--display);
  letter-spacing: -0.025em;
  overflow-wrap: anywhere;
}
p {
  color: var(--text-soft);
  line-height: 1.7;
}
.team-list,
.team-members {
  list-style: none;
  padding: 0;
  margin: 1.5rem 0;
  display: grid;
  gap: 0.75rem;
}
.team-list > li,
.team-members > li {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  align-items: center;
  padding: 1.1rem;
  border: 1px solid var(--line);
  border-radius: 1rem;
  background: var(--canvas);
}
li > div {
  min-width: 0;
}
li strong {
  display: block;
  overflow-wrap: anywhere;
}
li span {
  display: block;
  font-size: 0.8rem;
  color: var(--text-soft);
  margin-top: 0.3rem;
}
li > a {
  font-size: 0.85rem;
}
button {
  min-height: 44px;
  padding: 0.6rem 0.85rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.65rem;
  background: var(--surface);
  color: var(--text);
  font-size: 0.85rem;
}
.team-panel__empty {
  padding: 1.3rem;
  border: 1px dashed var(--line-strong);
  border-radius: 1rem;
  background: var(--canvas);
  font-size: 0.9rem;
}
.team-accept {
  margin-top: 1.5rem;
  border-top: 1px solid var(--line);
  padding-top: 1rem;
}
.team-accept summary {
  min-height: 44px;
  padding: 0.6rem 0;
  cursor: pointer;
  font-weight: 600;
}
.team-accept .flow-button,
.team-invite .flow-button {
  justify-self: start;
}
.team-management {
  margin-top: 2rem;
  padding-top: 2rem;
  border-top: 1px solid var(--line);
}
.team-actions {
  display: flex;
  gap: 0.6rem;
  flex-wrap: wrap;
  align-items: center;
}
.team-invite {
  max-width: 38rem;
  margin-top: 2rem;
}
.team-invite h3 {
  margin: 0;
}
.team-issued {
  padding: 1.3rem;
  background: var(--canvas);
  border: 1px solid var(--line);
  border-radius: 1rem;
  margin-block: 2rem;
}
.team-issued input {
  width: 100%;
  padding: 1rem;
  color: var(--text);
  background: var(--surface);
  border: 1px solid var(--line-strong);
  border-radius: 0.5rem;
}
.team-issued label {
  display: grid;
  gap: 0.7rem;
  margin: 1rem 0;
}
.team-issued .team-actions {
  margin-top: 1rem;
}
.team-leave {
  margin-top: 2rem;
}
@media (max-width: 650px) {
  .team-list > li,
  .team-members > li {
    align-items: start;
    flex-direction: column;
  }
  .team-panel__heading > span {
    display: none;
  }
}
</style>
