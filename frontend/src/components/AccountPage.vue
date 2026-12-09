<script setup lang="ts">
import { t } from '../i18n'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  accountCapabilities,
  currentUser,
  enableOrganizer,
  loginPerson,
  logoutPerson,
  registerPerson,
  RadarApiError,
  type AccountCapabilities,
  type CurrentUser,
} from '../api/radar'
import { setPageMeta } from '../api/pageMeta'
import PreferencePanel from './PreferencePanel.vue'
import NotificationPanel from './NotificationPanel.vue'
import { disconnectThisDevice } from '../api/notifications'
import SiteConnectionPanel from './SiteConnectionPanel.vue'
import TeamPanel from './TeamPanel.vue'
import OrganizationRequestPanel from './OrganizationRequestPanel.vue'
const teamPanel = ref<InstanceType<typeof TeamPanel> | null>(null)
import RequestLoader from './RequestLoader.vue'
import { takeInvitation } from '../api/invitationLink'
import { takeSecurityProof, type SecurityProof } from '../api/securityLink'
import AccountRecovery from './AccountRecovery.vue'
import EmailSecurityPanel from './EmailSecurityPanel.vue'
import InstitutionalAccess from './InstitutionalAccess.vue'
function stripSecurityProof(kind: SecurityProof['kind']) {
  history.replaceState(
    history.state,
    '',
    `${location.pathname}${location.search}#${kind === 'verify' ? 'perfil' : 'recuperar'}`,
  )
}
const pendingSecurity = ref(takeSecurityProof(location.hash, stripSecurityProof))
const recoveryRequested = ref(false),
  securityNotice = ref('')
const pendingInvitation = ref(
  takeInvitation(location.hash, () => {
    history.replaceState(history.state, '', `${location.pathname}${location.search}#equipos`)
  }),
)
const user = ref<CurrentUser | null>(null),
  capabilities = ref<AccountCapabilities | null>(null),
  view = ref<'login' | 'register'>('login')
const showInstitutional = computed(
  () => !!capabilities.value?.institutional_enabled && user.value?.account_type === 'person',
)
const loadFailed = ref(false)
const loading = ref(true),
  saving = ref(false),
  error = ref(''),
  showPassword = ref(false)
const acceptLegal = ref(false)
const form = ref({ username: '', public_name: '', email: '', password: '' })
function selectView(next: 'login' | 'register') {
  view.value = next
  error.value = ''
  form.value.password = ''
  showPassword.value = false
  acceptLegal.value = false
}
async function load() {
  loading.value = true
  error.value = ''
  const results = await Promise.allSettled([accountCapabilities(), currentUser()])
  if (results[0].status === 'fulfilled') capabilities.value = results[0].value
  else {
    capabilities.value = null
    error.value =
      results[0].reason instanceof Error
        ? results[0].reason.message
        : 'No se pudo consultar la cuenta. Vuelve a intentar.'
  }
  if (results[1].status === 'fulfilled') user.value = results[1].value
  else if (
    results[1].reason instanceof RadarApiError &&
    [401, 403].includes(results[1].reason.status)
  )
    user.value = null
  else
    error.value =
      results[1].reason instanceof Error
        ? results[1].reason.message
        : 'No se pudo comprobar tu sesión. Vuelve a intentar.'
  loadFailed.value = !!error.value
  loading.value = false
}
async function submit() {
  saving.value = true
  error.value = ''
  try {
    user.value =
      view.value === 'register'
        ? await registerPerson({
            ...form.value,
            username: form.value.username.trim(),
            public_name: form.value.public_name.trim(),
            email: form.value.email.trim(),
            accept_terms: acceptLegal.value,
            privacy_acknowledged: acceptLegal.value,
            terms_version: capabilities.value?.terms_version || '',
            privacy_version: capabilities.value?.privacy_version || '',
          })
        : await loginPerson({ email: form.value.email, password: form.value.password })
    form.value.password = ''
    showPassword.value = false
    await nextTick()
    document
      .getElementById(
        pendingSecurity.value?.kind === 'verify' ? 'email-security-title' : 'account-title',
      )
      ?.focus()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'No se pudo completar la solicitud.'
  } finally {
    saving.value = false
  }
}

async function activate() {
  saving.value = true
  error.value = ''
  try {
    user.value = await enableOrganizer()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'No se pudo activar el perfil.'
  } finally {
    saving.value = false
  }
}

async function closeSession() {
  saving.value = true
  error.value = ''
  try {
    await disconnectThisDevice()
    await logoutPerson()
    user.value = null
    view.value = 'login'
    form.value = { username: '', public_name: '', email: '', password: '' }
    showPassword.value = false
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'No se pudo cerrar la sesión.'
  } finally {
    saving.value = false
  }
}

watch(user, async (value) => {
  if (
    value &&
    [
      '#gustos',
      '#equipos',
      '#conectar-sitio',
      '#perfil',
      '#solicitudes-organizacion',
      '#agendas-organizacion',
    ].includes(location.hash)
  ) {
    await nextTick()
    document.getElementById(location.hash.slice(1))?.scrollIntoView({ block: 'start' })
  }
})
onMounted(() => {
  setPageMeta(
    'Tu cuenta',
    'Accede a Radar Cultural y participa como difusor cultural.',
    'noindex, nofollow',
  )
  void load()
  window.addEventListener('hashchange', receiveInvitation)
})
function receiveInvitation() {
  const proof = takeSecurityProof(location.hash, stripSecurityProof)
  if (proof) {
    pendingSecurity.value = proof
    pendingInvitation.value = ''
    recoveryRequested.value = false
    return
  }
  const token = takeInvitation(location.hash, () => {
    history.replaceState(history.state, '', `${location.pathname}${location.search}#equipos`)
  })
  if (token) {
    pendingInvitation.value = token
    pendingSecurity.value = null
    recoveryRequested.value = false
  }
}
function openRecovery() {
  form.value.password = ''
  showPassword.value = false
  securityNotice.value = ''
  recoveryRequested.value = true
}
function cancelRecovery() {
  recoveryRequested.value = false
  if (pendingSecurity.value?.kind === 'reset') pendingSecurity.value = null
}
async function securityChanged(kind: 'verify' | 'reset') {
  pendingSecurity.value = null
  recoveryRequested.value = false
  securityNotice.value =
    kind === 'verify'
      ? 'Correo verificado para esta cuenta.'
      : 'Contraseña actualizada. Inicia sesión de nuevo en la cuenta recuperada.'
  await load()
}
onBeforeUnmount(() => window.removeEventListener('hashchange', receiveInvitation))
</script>
<template>
  <section
    class="account-page flow-page"
    :aria-labelledby="
      !loading && capabilities && (recoveryRequested || pendingSecurity?.kind === 'reset')
        ? 'recovery-title'
        : 'account-title'
    "
  >
    <p v-if="securityNotice" class="page-width flow-status" role="status">
      {{ t(securityNotice) }}
    </p>
    <div v-if="loading" class="page-width account-loading">
      <RequestLoader text="Comprobando tu sesión…" />
    </div>
    <AccountRecovery
      v-else-if="capabilities && (recoveryRequested || pendingSecurity?.kind === 'reset')"
      :token="pendingSecurity?.kind === 'reset' ? pendingSecurity.token : undefined"
      :enabled="!!capabilities.account_security_enabled"
      :mail-enabled="!!capabilities.email_delivery_enabled"
      :initial-email="user?.email"
      :contact-email="capabilities.legal?.contact_email"
      @cancel="cancelRecovery"
      @changed="securityChanged('reset')"
    />
    <div v-else-if="user" class="page-width account-dashboard">
      <header class="account-dashboard__heading">
        <div>
          <p class="flow-kicker">{{ t('Tu espacio cultural') }}</p>
          <h1 id="account-title" tabindex="-1">
            {{ t('Hola,') }}{{ user.public_name || user.username }}
          </h1>
          <p>{{ t('Descubre a tu manera y comparte lo que sucede.') }}</p>
        </div>
        <a class="flow-button flow-button--quiet" href="/agenda/">{{
          t('Explorar la agenda ↗')
        }}</a>
      </header>
      <div class="account-dashboard__layout">
        <nav class="account-nav" :aria-label="t('Secciones de mi cuenta')">
          <a href="#perfil">{{ t('Mi perfil') }}<span aria-hidden="true">↘</span></a
          ><a href="#gustos">{{ t('Qué me mueve') }}<span aria-hidden="true">↘</span></a
          ><a href="#equipos">{{ t('Equipos') }}<span aria-hidden="true">↘</span></a
          ><a v-if="showInstitutional" href="#agendas-organizacion"
            >{{ t('Agendas de organización') }}<span aria-hidden="true">↘</span></a
          ><a href="#conectar-sitio"
            >{{ t('Mi sitio y Radar') }}<span aria-hidden="true">↘</span></a
          >
        </nav>
        <div class="account-dashboard__content">
          <section id="perfil" class="flow-panel" aria-labelledby="profile-title">
            <p class="flow-kicker">{{ t('Sesión privada') }}</p>
            <h2 id="profile-title">{{ t('Mi perfil') }}</h2>
            <dl class="account-identity">
              <div>
                <dt>{{ t('Nombre de usuario') }}</dt>
                <dd>{{ user.username }}</dd>
              </div>
              <div>
                <dt>{{ t('Correo de la cuenta') }}</dt>
                <dd>{{ user.email }}</dd>
              </div>
              <div>
                <dt>{{ t('Participación') }}</dt>
                <dd>{{ user.is_organizer ? 'Difusor cultural' : 'Cuenta de exploración' }}</dd>
              </div>
            </dl>
            <p v-if="user.account_type === 'organization'" class="flow-note">
              {{
                t(
                  'Esta es una cuenta administrada de organización. La coordinación administra su verificación; las nuevas organizaciones colaboran con membresías personales.',
                )
              }}
            </p>
            <p v-if="!user.is_organizer" class="flow-note">
              {{
                t(
                  'Activa el perfil difusor para preparar borradores. Cada envío pasa por revisión editorial.',
                )
              }}
            </p>
            <div class="flow-actions">
              <a v-if="user.is_organizer" class="flow-button" href="/publicar/">{{
                t('Preparar y revisar mis eventos ↗')
              }}</a
              ><button
                v-else-if="capabilities?.contributions_enabled && user.account_type === 'person'"
                class="flow-button"
                type="button"
                :disabled="saving"
                @click="activate"
              >
                {{ t('Activar perfil difusor') }}</button
              ><a href="/widgets/" class="flow-button flow-button--quiet">{{
                t('Crear un widget')
              }}</a
              ><button
                type="button"
                class="account-signout"
                :disabled="saving"
                @click="closeSession"
              >
                {{ t('Cerrar sesión') }}
              </button>
            </div>
            <p v-if="!capabilities?.contributions_enabled" class="flow-note">
              {{
                t(
                  'Las contribuciones están temporalmente desactivadas mientras se completan los textos legales.',
                )
              }}
            </p>
          </section>
          <div class="flow-panel">
            <EmailSecurityPanel
              :verified="!!user.email_verified"
              :token="pendingSecurity?.kind === 'verify' ? pendingSecurity.token : undefined"
              :enabled="!!capabilities?.account_security_enabled"
              :mail-enabled="!!capabilities?.email_delivery_enabled"
              @verified="securityChanged('verify')"
              @discard="pendingSecurity = null"
              @sign-out="closeSession"
              @recover="openRecovery"
            />
          </div>
          <NotificationPanel />
          <div class="flow-panel"><PreferencePanel /></div>
          <div class="flow-panel">
            <OrganizationRequestPanel
              :enabled="!!capabilities?.organization_requests_enabled"
              :diffusor="user.account_type === 'person' && user.is_organizer"
              @refresh-teams="teamPanel?.reload()"
            />
          </div>
          <div class="flow-panel">
            <TeamPanel
              ref="teamPanel"
              :enabled="!!capabilities?.contributions_enabled"
              :user-id="user.id"
              :email-enabled="!!capabilities?.email_delivery_enabled"
              :invitation-token="pendingInvitation"
              @clear-invitation="pendingInvitation = ''"
            />
          </div>
          <InstitutionalAccess v-if="showInstitutional" :verified="!!user.email_verified" />
          <SiteConnectionPanel :enabled="!!capabilities?.site_integrations_enabled" />
        </div>
      </div>
    </div>
    <div v-else class="page-width flow-layout account-access">
      <div class="flow-intro">
        <p class="flow-kicker">{{ t('Tu lugar en Radar Cultural') }}</p>
        <h1 id="account-title" tabindex="-1">{{ t('La cultura también empieza contigo') }}</h1>
        <p>
          {{
            t(
              'Explora sin cuenta. Entra para guardar tus gustos o preparar eventos con un perfil difusor.',
            )
          }}
        </p>
        <div class="account-access__art" aria-hidden="true"><i></i><i></i><i></i></div>
        <a href="/agenda/">{{ t('Seguir explorando la agenda ↗') }}</a>
      </div>
      <div class="flow-panel">
        <div v-if="pendingSecurity?.kind === 'verify'" class="flow-note" role="status">
          <p>
            {{
              t(
                'Tienes un enlace para verificar tu correo. Entra con la cuenta que lo solicitó; después podrás confirmarlo.',
              )
            }}
          </p>
          <p>
            {{ t('El enlace sólo se conserva en esta pantalla. No se acepta automáticamente.') }}
          </p>
          <button type="button" @click="pendingSecurity = null">
            {{ t('Descartar este enlace') }}
          </button>
        </div>
        <div v-if="pendingInvitation" class="flow-note" role="status">
          <p>
            {{
              t(
                'Tienes una invitación de equipo. Entra o crea una cuenta con el correo destinatario; después podrás aceptarla.',
              )
            }}
          </p>
          <p>
            {{ t('El enlace sólo se conserva en esta pantalla. No se acepta automáticamente.') }}
          </p>
          <button type="button" @click="pendingInvitation = ''">
            {{ t('Descartar invitación de esta pantalla') }}
          </button>
        </div>
        <div v-if="!capabilities || loadFailed" class="account-unavailable">
          <h2>{{ t('La cuenta no está disponible') }}</h2>
          <p>{{ t('Comprueba tu conexión y vuelve a consultar el servicio.') }}</p>
          <button class="flow-button" type="button" @click="load">
            {{ t('Volver a consultar') }}
          </button>
        </div>
        <template v-else>
          <div class="flow-tabs" role="group" :aria-label="t('Acceso a la cuenta')">
            <button
              id="tab-login"
              type="button"
              :aria-pressed="view === 'login'"
              aria-controls="account-form"
              @click="selectView('login')"
            >
              {{ t('Entrar') }}</button
            ><button
              v-if="capabilities.registration_enabled"
              id="tab-register"
              type="button"
              :aria-pressed="view === 'register'"
              aria-controls="account-form"
              @click="selectView('register')"
            >
              {{ t('Crear cuenta') }}
            </button>
          </div>
          <h2>{{ view === 'register' ? 'Abre tu cuenta' : 'Entra a tu espacio' }}</h2>
          <button
            v-if="view === 'login'"
            type="button"
            class="account-password-toggle"
            @click="openRecovery"
          >
            {{ t('Olvidé mi contraseña') }}
          </button>
          <p v-if="!capabilities.registration_enabled" class="flow-note">
            {{
              t(
                'El registro público abrirá cuando se publiquen el aviso integral de privacidad y los términos definitivos. Las cuentas existentes pueden entrar.',
              )
            }}
          </p>
          <form id="account-form" class="flow-form" :aria-busy="saving" @submit.prevent="submit">
            <template v-if="view === 'register' && capabilities.registration_enabled">
              <label for="account-username"
                >{{ t('Nombre de usuario')
                }}<input
                  id="account-username"
                  v-model="form.username"
                  name="username"
                  autocomplete="username"
                  autocapitalize="none"
                  :spellcheck="false"
                  aria-describedby="username-help"
                  required
                  maxlength="150"
              /></label>
              <p id="username-help" class="flow-note account-help">
                {{ t('Hasta 150 caracteres. Letras, números y los signos @ . + - _') }}
              </p>
              <label for="account-public-name"
                >{{ t('Nombre público (opcional)')
                }}<input
                  id="account-public-name"
                  v-model="form.public_name"
                  name="nickname"
                  autocomplete="nickname"
                  maxlength="150"
              /></label> </template
            ><label for="account-email"
              >{{ t('Correo electrónico')
              }}<input
                id="account-email"
                v-model.trim="form.email"
                name="email"
                type="email"
                autocomplete="email"
                autocapitalize="none"
                :spellcheck="false"
                maxlength="254"
                required /></label
            ><label for="account-password"
              >{{ t('Contraseña')
              }}<input
                id="account-password"
                v-model="form.password"
                name="password"
                :type="showPassword ? 'text' : 'password'"
                :autocomplete="view === 'register' ? 'new-password' : 'current-password'"
                maxlength="4096"
                required /></label
            ><button
              class="account-password-toggle"
              type="button"
              :aria-pressed="showPassword"
              @click="showPassword = !showPassword"
            >
              {{ showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña' }}
            </button>
            <label v-if="view === 'register'" class="account-legal-consent">
              <input v-model="acceptLegal" type="checkbox" required />
              <span
                >{{ t('Soy mayor de edad, acepto los')
                }}<a href="/terminos/" target="_blank" rel="noopener">{{ t('términos') }}</a
                >{{ t('y he leído el')
                }}<a href="/privacidad/" target="_blank" rel="noopener">{{
                  t('aviso de privacidad')
                }}</a
                >.</span
              >
            </label>
            <button class="flow-button" type="submit" :disabled="saving">
              {{
                saving
                  ? 'Consultando…'
                  : view === 'register'
                    ? 'Crear cuenta'
                    : 'Entrar a mi cuenta'
              }}
            </button>
            <p class="flow-note account-legal">
              {{ t('Tu correo y tu sesión son privados. Consulta el')
              }}<a href="/privacidad/">{{ t('aviso de privacidad') }}</a
              >{{ t('y los') }}<a href="/terminos/">{{ t('términos de uso') }}</a
              >{{
                t(
                  '. Activar el perfil difusor permite preparar propuestas; la publicación sigue requiriendo revisión editorial.',
                )
              }}
            </p>
          </form>
        </template>
      </div>
    </div>
    <div v-if="error" class="page-width">
      <p class="flow-error" role="alert">{{ t(error) }}</p>
      <button class="account-retry" type="button" @click="load">
        {{ t('Volver a comprobar sesión') }}
      </button>
    </div>
  </section>
</template>
<style scoped>
.account-legal-consent {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
}
.account-legal-consent input {
  flex: 0 0 auto;
  width: 1.25rem;
  height: 1.25rem;
  margin-top: 0.2rem;
}
.account-legal-consent span {
  font-size: 0.9rem;
  line-height: 1.5;
}

.account-loading {
  min-height: 50svh;
}
.account-access .flow-intro h1 {
  font-size: clamp(2.8rem, 5.8vw, 5.8rem);
  line-height: 1.12;
  max-width: 13ch;
}
.account-access .flow-intro > a {
  display: inline-block;
  font-size: 0.85rem;
  margin-top: 1rem;
  min-height: 44px;
  padding-block: 0.6rem;
}
.account-access__art {
  display: flex;
  gap: 0.7rem;
  margin: 2rem 0;
}
.account-access__art i {
  width: 3rem;
  height: 3rem;
  background: var(--coral);
  border-radius: 50%;
}
.account-access__art i:nth-child(2) {
  background: var(--amber);
  border-radius: 1rem 0 0 0;
  transform: rotate(-10deg);
}
.account-access__art i:nth-child(3) {
  background: var(--wine);
  border-radius: 0.5rem;
  transform: rotate(10deg);
}
.account-help {
  margin: -0.5rem 0 0;
  font-weight: 400;
}
.account-password-toggle {
  justify-self: end;
  border: 0;
  background: transparent;
  min-height: 44px;
  padding: 0.4rem 0;
  font-size: 0.85rem;
  text-decoration: underline;
  text-underline-offset: 0.3em;
  margin-top: -0.5rem;
}
.account-legal {
  margin: 0;
}
.account-dashboard__heading {
  display: flex;
  align-items: end;
  justify-content: space-between;
  gap: 2rem;
  margin-bottom: 3rem;
}
.account-dashboard h1 {
  font: 600 clamp(2.3rem, 5vw, 4.7rem)/1.17 var(--display);
  letter-spacing: -0.05em;
  overflow-wrap: anywhere;
  margin: 0;
}
.account-dashboard__heading p:last-child {
  color: var(--text-soft);
  line-height: 1.7;
  margin: 1.2rem 0 0;
}
.account-dashboard__layout {
  display: grid;
  grid-template-columns: 13rem minmax(0, 1fr);
  gap: 3rem;
  align-items: start;
}
.account-nav {
  display: grid;
  position: sticky;
  top: 7rem;
  gap: 0.65rem;
}
.account-nav a {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  min-height: 44px;
  padding: 0.9rem 1rem;
  border: 1px solid var(--line);
  border-radius: 0.8rem;
  background: var(--surface);
  text-decoration: none;
  font-size: 0.85rem;
}
.account-nav a:hover {
  color: var(--accent-ink);
}
.account-dashboard__content {
  min-width: 0;
  display: grid;
  gap: 2rem;
}
.account-dashboard__content > section,
.account-dashboard__content :deep(#gustos),
.account-dashboard__content :deep(#conectar-sitio) {
  scroll-margin-top: 7rem;
}
.account-dashboard__content > :deep(.site-connection) {
  margin: 0;
  padding: clamp(1.5rem, 3.5vw, 3rem);
  background: var(--surface);
}
.account-dashboard__content :deep(.preferences) {
  margin-top: 0;
  border: 0;
  padding: 0;
  background: none;
}
.account-identity {
  display: grid;
  gap: 1rem;
  margin: 1.5rem 0;
}
.account-identity > div {
  display: grid;
  grid-template-columns: 10rem minmax(0, 1fr);
  gap: 1rem;
  padding-bottom: 1rem;
  border-bottom: 1px solid var(--line);
}
.account-identity dt {
  font-size: 0.8rem;
  color: var(--text-soft);
}
.account-identity dd {
  margin: 0;
  overflow-wrap: anywhere;
  font-size: 0.95rem;
}
.account-signout,
.account-retry {
  border: 1px solid var(--line-strong);
  background: var(--surface);
  border-radius: 0.7rem;
  padding: 0.7rem 1rem;
  min-height: 44px;
  font-size: 0.85rem;
}
.account-access .flow-panel h2 {
  font-size: clamp(1.8rem, 3vw, 2.6rem);
  line-height: 1.2;
}
.account-dashboard .flow-panel {
  min-width: 0;
}
.account-dashboard :deep(.flow-panel h2) {
  overflow-wrap: anywhere;
}
.account-access input {
  font-size: 1rem;
}
.account-access .flow-button {
  border-radius: 0.8rem;
}
@media (max-width: 850px) {
  .account-dashboard__layout {
    grid-template-columns: 1fr;
    gap: 2rem;
  }
  .account-nav {
    position: static;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .account-dashboard__heading {
    align-items: start;
    flex-direction: column;
  }
  .account-identity > div {
    grid-template-columns: 1fr;
    gap: 0.4rem;
  }
}
@media (max-width: 550px) {
  .account-access .flow-intro h1 {
    font-size: clamp(2.5rem, 11vw, 3.3rem);
    max-width: 16ch;
  }
  .account-access__art {
    display: none;
  }
  .account-access .flow-intro h1 {
    font-size: 2.3rem;
  }
  .account-access .flow-intro > p:not(.flow-kicker) {
    font-size: 1rem;
    margin: 1rem 0;
  }
  .account-access .flow-intro > a {
    margin-top: 0;
  }
  .account-nav a {
    font-size: 0.8rem;
    padding: 0.8rem;
  }
  .account-dashboard__heading {
    margin-bottom: 2rem;
  }
}
</style>
