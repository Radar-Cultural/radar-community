<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  ownOrganizations,
  organizationMembers,
  inviteMember,
  acceptInvitation,
  revokeInvitation,
  changeMember,
  leaveOrganization,
  type Membership,
  type Invitation,
} from '../api/teams'
import RequestLoader from './RequestLoader.vue'
import ConfirmAction from './ConfirmAction.vue'
defineProps<{ enabled: boolean; userId: string }>()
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
const email = ref(''),
  role = ref<'admin' | 'editor'>('editor'),
  token = ref(''),
  issued = ref<Invitation | null>(null),
  issuedFor = ref(''),
  copyError = ref(false)
const action = ref<{ kind: 'promote' | 'demote' | 'revoke' | 'leave'; member?: Membership } | null>(
  null,
)
function message(cause: unknown) {
  return cause instanceof Error ? cause.message : 'No se pudo completar. Vuelve a intentar.'
}
async function load(next = page.value) {
  loading.value = true
  error.value = ''
  try {
    const result = await ownOrganizations(next)
    teams.value = result.results
    page.value = next
    hasNext.value = !!result.next
    if (selected.value)
      selected.value = result.results.find((m) => m.id === selected.value?.id) || null
  } catch (cause) {
    error.value = message(cause)
  } finally {
    loading.value = false
  }
}
async function showMembers(team: Membership, next = 1) {
  selected.value = team
  membersLoading.value = true
  error.value = ''
  try {
    const result = await organizationMembers(team.organization.slug, next)
    members.value = result.results
    membersPage.value = next
    membersNext.value = !!result.next
  } catch (cause) {
    error.value = message(cause)
    members.value = []
  } finally {
    membersLoading.value = false
  }
}
async function invite() {
  if (!selected.value) return
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    issued.value = await inviteMember(
      selected.value.organization.slug,
      email.value.trim(),
      role.value,
    )
    issuedFor.value = selected.value.organization.slug
    email.value = ''
    copyError.value = false
  } catch (cause) {
    error.value = message(cause)
  } finally {
    saving.value = false
  }
}
async function accept() {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    await acceptInvitation(token.value)
    token.value = ''
    notice.value = 'Invitación aceptada. Tu equipo ya aparece aquí.'
    await load(1)
  } catch (cause) {
    error.value = message(cause)
  } finally {
    saving.value = false
  }
}
async function copy() {
  if (!issued.value) return
  try {
    await navigator.clipboard.writeText(issued.value.token)
    notice.value = 'Código copiado. Compártelo sólo con la persona invitada.'
    copyError.value = false
  } catch {
    copyError.value = true
  }
}
function clearCode() {
  issued.value = null
  issuedFor.value = ''
  copyError.value = false
}
async function revoke() {
  if (!issued.value || !issuedFor.value) return
  saving.value = true
  error.value = ''
  try {
    await revokeInvitation(issuedFor.value, issued.value.id)
    clearCode()
    notice.value = 'Invitación revocada.'
  } catch (cause) {
    error.value = message(cause)
  } finally {
    saving.value = false
  }
}
async function confirm() {
  if (!action.value || !selected.value) return
  saving.value = true
  error.value = ''
  try {
    if (action.value.kind === 'leave') {
      await leaveOrganization(selected.value.organization.slug)
      selected.value = null
      await load(1)
      notice.value = 'Has salido de la organización.'
    } else if (action.value.member) {
      await changeMember(
        selected.value.organization.slug,
        action.value.member.id,
        action.value.kind,
      )
      await showMembers(selected.value, membersPage.value)
      notice.value = 'Se actualizó el acceso del integrante.'
    }
    action.value = null
  } catch (cause) {
    error.value = message(cause)
    action.value = null
  } finally {
    saving.value = false
  }
}
function actionTitle() {
  if (!action.value) return ''
  const name = action.value.member?.public_name || 'esta persona'
  return action.value.kind === 'leave'
    ? `¿Salir de ${selected.value?.organization.name}?`
    : action.value.kind === 'promote'
      ? `¿Dar administración a ${name}?`
      : action.value.kind === 'demote'
        ? `¿Cambiar a editor a ${name}?`
        : `¿Revocar el acceso de ${name}?`
}
onMounted(() => void load())
</script>
<template>
  <section id="equipos" class="team-panel" aria-labelledby="teams-title">
    <div class="team-panel__heading">
      <div>
        <p class="flow-kicker">Trabajar en comunidad</p>
        <h2 id="teams-title">Equipos y organizaciones</h2>
      </div>
      <span aria-hidden="true">↗</span>
    </div>
    <p>
      Colabora con tu cuenta personal. Las membresías indican qué organización puedes representar al
      preparar borradores.
    </p>
    <RequestLoader v-if="loading" text="Consultando tus equipos…" />
    <template v-else>
      <ul v-if="teams.length" class="team-list">
        <li v-for="team in teams" :key="team.id">
          <div>
            <strong>{{ team.organization.name }}</strong
            ><span
              >{{ team.role === 'admin' ? 'Administración' : 'Edición' }} ·
              {{
                team.organization.verified ? 'Organización verificada' : 'Verificación pendiente'
              }}</span
            >
          </div>
          <button v-if="team.role === 'admin'" type="button" @click="showMembers(team)">
            Gestionar equipo ↗</button
          ><a v-else href="/publicar/">Preparar un borrador ↗</a>
        </li>
      </ul>
      <p v-else-if="!error" class="team-panel__empty">
        Todavía no perteneces a un equipo. Las organizaciones se crean y verifican mediante la
        coordinación de Radar; después pueden invitarte.
      </p>
      <div v-if="page > 1 || hasNext" class="team-actions">
        <button type="button" :disabled="page === 1" @click="load(page - 1)">Anterior</button
        ><span>Página {{ page }}</span
        ><button type="button" :disabled="!hasNext" @click="load(page + 1)">Siguiente</button>
      </div>
    </template>
    <p v-if="!enabled" class="flow-note">
      La gestión de equipos está temporalmente desactivada. Puedes consultar las membresías
      existentes.
    </p>
    <details v-if="enabled" class="team-accept">
      <summary>Tengo una invitación</summary>
      <form class="flow-form" @submit.prevent="accept">
        <label for="team-invitation"
          >Código de invitación<input
            id="team-invitation"
            v-model="token"
            type="password"
            autocomplete="off"
            minlength="32"
            maxlength="128"
            required
            spellcheck="false"
        /></label>
        <p class="flow-note">
          Usa la cuenta del correo al que te invitaron. El código no se guarda en este dispositivo.
        </p>
        <button class="flow-button" type="submit" :disabled="saving">Aceptar invitación</button>
      </form>
    </details>
    <div v-if="selected" class="team-management">
      <div class="team-panel__heading">
        <h3>{{ selected.organization.name }}</h3>
        <button type="button" aria-label="Cerrar gestión del equipo" @click="selected = null">
          Cerrar
        </button>
      </div>
      <RequestLoader v-if="membersLoading" text="Consultando integrantes…" />
      <ul v-else class="team-members">
        <li v-for="member in members" :key="member.id">
          <div>
            <strong>{{ member.public_name }}</strong
            ><span
              >{{
                !member.active
                  ? 'Acceso revocado'
                  : member.role === 'admin'
                    ? 'Administración'
                    : 'Edición'
              }}{{ member.user_id === userId ? ' · Tú' : '' }}</span
            >
          </div>
          <div v-if="enabled && member.active && member.user_id !== userId" class="team-actions">
            <button
              type="button"
              :disabled="saving"
              @click="action = { kind: member.role === 'admin' ? 'demote' : 'promote', member }"
            >
              {{ member.role === 'admin' ? 'Cambiar a editor' : 'Dar administración' }}</button
            ><button type="button" :disabled="saving" @click="action = { kind: 'revoke', member }">
              Revocar acceso
            </button>
          </div>
        </li>
      </ul>
      <div v-if="membersPage > 1 || membersNext" class="team-actions">
        <button
          type="button"
          :disabled="membersPage === 1"
          @click="showMembers(selected, membersPage - 1)"
        >
          Integrantes anteriores</button
        ><button
          type="button"
          :disabled="!membersNext"
          @click="showMembers(selected, membersPage + 1)"
        >
          Más integrantes
        </button>
      </div>
      <form
        v-if="enabled && selected.organization.verified && !issued"
        class="flow-form team-invite"
        @submit.prevent="invite"
      >
        <h3>Invitar a una persona</h3>
        <label for="team-email"
          >Correo de la persona<input
            id="team-email"
            v-model="email"
            type="email"
            autocomplete="off"
            required
            maxlength="254" /></label
        ><label for="team-role"
          >Rol<select id="team-role" v-model="role">
            <option value="editor">Edición de borradores</option>
            <option value="admin">Administración del equipo</option>
          </select></label
        >
        <p class="flow-note">
          Administración también permite invitar y gestionar integrantes. La publicación de eventos
          sigue a cargo del equipo editorial de Radar.
        </p>
        <button class="flow-button" type="submit" :disabled="saving">Crear invitación</button>
      </form>
      <div v-if="issued && issuedFor === selected.organization.slug" class="team-issued">
        <h3>Invitación preparada</h3>
        <p>
          Comparte el código por un canal privado. Sólo se muestra en esta vista; no se envió ningún
          correo. Caduca el
          {{
            new Intl.DateTimeFormat('es-MX', { dateStyle: 'medium', timeStyle: 'short' }).format(
              new Date(issued.expires_at),
            )
          }}.
        </p>
        <button type="button" @click="copy">Copiar código de invitación</button
        ><label v-if="copyError" for="team-code"
          >Copia el código manualmente<input
            id="team-code"
            :value="issued.token"
            readonly
            @focus="($event.target as HTMLInputElement).select()"
        /></label>
        <div class="team-actions">
          <button type="button" :disabled="saving" @click="revoke">Revocar esta invitación</button
          ><button type="button" @click="clearCode">Cerrar este código</button>
        </div>
      </div>
      <button
        v-if="enabled"
        class="team-leave"
        type="button"
        :disabled="saving"
        @click="action = { kind: 'leave' }"
      >
        Salir de esta organización
      </button>
      <p class="flow-note">
        Para transferir la administración, da primero ese rol a otra persona. El servidor impide
        dejar al equipo sin administración.
      </p>
    </div>
    <p v-if="error" class="flow-error" role="alert">
      {{ error }} <button type="button" @click="load()">Volver a consultar equipos</button>
    </p>
    <p v-if="notice" class="flow-status" role="status">{{ notice }}</p>
    <ConfirmAction
      :open="!!action"
      :title="actionTitle()"
      description="Cambiará el acceso de la cuenta al equipo y a sus borradores. La publicación editorial conserva sus permisos propios."
      :action="action?.kind === 'leave' ? 'Salir de la organización' : 'Confirmar cambio de acceso'"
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
