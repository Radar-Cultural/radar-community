<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { DateTime } from 'luxon'
import {
  accountCapabilities,
  RadarApiError,
  discardDraft,
  createDraft,
  currentUser,
  enableOrganizer,
  listCategories,
  listOwnEvents,
  submitDraft,
  updateDraft,
  type CulturalCategory,
  type CurrentUser,
  type EventDraftInput,
  type OwnEvent,
} from '../api/radar'
import { setPageMeta } from '../api/pageMeta'
import {
  captureDraftInstants,
  resolveDraftInstants,
  resolveDraftStart,
  type DraftInstantSnapshot,
} from '../api/draftInstants'
import { ownOrganizations, type Membership } from '../api/teams'
import RequestLoader from './RequestLoader.vue'
import ConfirmAction from './ConfirmAction.vue'

type FormState = {
  eventKind: 'occurrence' | 'series' | 'festival'
  parentId: string
  publisherId: string
  organizerId: string
  externalOrganizerName: string
  contributionRole: 'organizer' | 'public_source'
  languageCode: string
  accessibility: string
  title: string
  summary: string
  description: string
  localStart: string
  localEnd: string
  timeZone: string
  attendanceMode: EventDraftInput['attendance_mode']
  placeName: string
  address: string
  locality: string
  region: string
  countryCode: string
  latitude: string
  longitude: string
  locationDetails: string
  onlineUrl: string
  sourceUrl: string
  admissionType: 'free' | 'paid'
  price: string
  currency: string
  categoryIds: string[]
}

function emptyForm(): FormState {
  return {
    eventKind: 'occurrence',
    parentId: '',
    publisherId: '',
    organizerId: '',
    externalOrganizerName: '',
    contributionRole: 'organizer',
    languageCode: '',
    accessibility: '',
    title: '',
    summary: '',
    description: '',
    localStart: '',
    localEnd: '',
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
    attendanceMode: 'OfflineEventAttendanceMode',
    placeName: '',
    address: '',
    locality: '',
    region: '',
    countryCode: '',
    latitude: '',
    longitude: '',
    locationDetails: '',
    onlineUrl: '',
    sourceUrl: '',
    admissionType: 'free',
    price: '',
    currency: '',
    categoryIds: [],
  }
}

const user = ref<CurrentUser | null>(null)
const teams = ref<Membership[]>([]),
  ownPage = ref(1),
  ownNext = ref(false),
  ownCount = ref(0),
  discarding = ref<OwnEvent | null>(null)
const contributionCount = computed(
  () =>
    `${new Intl.NumberFormat('es-MX').format(ownCount.value)} ${new Intl.PluralRules('es-MX').select(ownCount.value) === 'one' ? 'contribución' : 'contribuciones'}`,
)
const hasTeam = computed(() => teams.value.some((team) => team.organization.verified))
const canContribute = computed(() => user.value?.is_organizer || hasTeam.value)
const parentChoices = computed(() =>
  events.value.filter(
    (event) =>
      event.id !== editingId.value && event.event_kind && event.event_kind !== 'occurrence',
  ),
)
const contributionsEnabled = ref(false)
const events = ref<OwnEvent[]>([])
const categories = ref<CulturalCategory[]>([])
const form = ref<FormState>(emptyForm())
const editingId = ref<string | null>(null)
const instantSnapshot = ref<DraftInstantSnapshot | null>(null)
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const notice = ref('')
const confirmsAccuracy = ref<Record<string, boolean>>({})
const confirmsRights = ref<Record<string, boolean>>({})
const zones = typeof Intl.supportedValuesOf === 'function' ? Intl.supportedValuesOf('timeZone') : []
const isOccurrence = computed(() => form.value.eventKind === 'occurrence')
const isPhysical = computed(
  () => isOccurrence.value && form.value.attendanceMode !== 'OnlineEventAttendanceMode',
)
const hasOnline = computed(
  () => isOccurrence.value && form.value.attendanceMode !== 'OfflineEventAttendanceMode',
)
const preview = computed(() => {
  if (!form.value.localStart || !form.value.timeZone) return ''
  try {
    const start = resolveDraftStart(
      {
        eventId: editingId.value,
        localStart: form.value.localStart,
        localEnd: form.value.localEnd,
        timeZone: form.value.timeZone,
      },
      instantSnapshot.value,
    )
    return `En tu zona: ${DateTime.fromISO(start).toLocal().setLocale('es').toLocaleString(DateTime.DATETIME_FULL)}`
  } catch {
    return ''
  }
})

async function load(page = ownPage.value) {
  loading.value = true
  error.value = ''
  try {
    const capabilities = await accountCapabilities()
    contributionsEnabled.value = capabilities.contributions_enabled
    try {
      user.value = await currentUser()
    } catch (cause) {
      if (cause instanceof RadarApiError && [401, 403].includes(cause.status)) user.value = null
      else throw cause
    }
    if (user.value) {
      teams.value = (await ownOrganizations()).results
    }
    if (canContribute.value && contributionsEnabled.value) {
      const [own, categoryPage] = await Promise.all([listOwnEvents(page), listCategories(1)])
      events.value = own.results
      ownPage.value = page
      ownNext.value = !!own.next
      ownCount.value = own.count
      if (!editingId.value && !user.value?.is_organizer)
        form.value.publisherId =
          teams.value.find((t) => t.organization.verified)?.organization.id || ''
      categories.value = categoryPage.results
    }
  } catch (cause) {
    error.value =
      cause instanceof Error
        ? cause.message
        : 'No pudimos consultar tus eventos. Inténtalo de nuevo.'
  } finally {
    loading.value = false
  }
}

async function activate() {
  saving.value = true
  error.value = ''
  try {
    user.value = await enableOrganizer()
    await load()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'No se pudo activar el perfil.'
  } finally {
    saving.value = false
  }
}

function draftInput(): EventDraftInput {
  const data = form.value
  if (
    data.admissionType === 'paid' &&
    (String(data.price).trim() === '' || !/^[A-Za-z]{3}$/.test(data.currency))
  ) {
    throw new Error('Indica precio y moneda ISO de tres letras para la entrada con costo.')
  }
  return {
    event_kind: data.eventKind,
    parent_id: data.parentId || null,
    publisher_id: data.publisherId || null,
    organizer_id: data.organizerId || null,
    contribution_role: data.contributionRole,
    external_organizer_name: data.externalOrganizerName.trim(),
    language_code: data.languageCode.trim(),
    accessibility: data.accessibility.trim(),
    title: data.title.trim(),
    summary: data.summary.trim(),
    description: data.description.trim(),
    ...resolveDraftInstants(
      {
        eventId: editingId.value,
        localStart: data.localStart,
        localEnd: data.localEnd,
        timeZone: data.timeZone,
      },
      instantSnapshot.value,
    ),
    time_zone: data.timeZone,
    attendance_mode: data.attendanceMode,
    place: isPhysical.value
      ? {
          name: data.placeName.trim(),
          address: data.address.trim(),
          locality: data.locality.trim(),
          region: data.region.trim(),
          country_code: data.countryCode.toUpperCase(),
          latitude: Number(data.latitude),
          longitude: Number(data.longitude),
        }
      : null,
    location_details: data.locationDetails.trim(),
    online_url: hasOnline.value ? data.onlineUrl.trim() : '',
    source_url: data.sourceUrl.trim(),
    admission_type: data.admissionType,
    admission_options:
      data.admissionType === 'paid'
        ? [
            {
              name: 'Entrada general',
              price: data.price,
              price_currency: data.currency.toUpperCase(),
            },
          ]
        : [],
    category_ids: data.categoryIds,
  }
}

async function save() {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    const payload = draftInput()
    if (editingId.value) await updateDraft(editingId.value, payload)
    else await createDraft(payload)
    notice.value = 'Borrador guardado. Revísalo antes de enviarlo.'
    editingId.value = null
    instantSnapshot.value = null
    form.value = emptyForm()
    await load(1)
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'No se pudo guardar el borrador.'
  } finally {
    saving.value = false
  }
}

function edit(event: OwnEvent) {
  const snapshot = captureDraftInstants(event)
  editingId.value = event.id
  instantSnapshot.value = snapshot
  form.value = {
    eventKind: event.event_kind || 'occurrence',
    parentId: event.parent_id || '',
    publisherId: event.publisher_id || '',
    organizerId: event.organizer_id || '',
    externalOrganizerName: event.external_organizer_name || '',
    contributionRole: event.contribution_role || 'organizer',
    languageCode: event.language_code || '',
    accessibility: event.accessibility || '',
    title: event.title,
    summary: event.summary,
    description: event.description,
    localStart: snapshot.localStart,
    localEnd: snapshot.localEnd,
    timeZone: event.time_zone,
    attendanceMode: event.attendance_mode,
    placeName: event.place?.name || '',
    address: event.place?.address || '',
    locality: event.place?.locality || '',
    region: event.place?.region || '',
    countryCode: event.place?.country_code || '',
    latitude: String(event.place?.latitude ?? ''),
    longitude: String(event.place?.longitude ?? ''),
    locationDetails: event.location_details || '',
    onlineUrl: event.online_url || '',
    sourceUrl: event.source_url,
    admissionType: event.admission_type || 'free',
    price: String(event.admission_options?.[0]?.price ?? ''),
    currency: event.admission_options?.[0]?.price_currency || '',
    categoryIds: event.category_ids || [],
  }
  void nextTick(() => {
    document.getElementById('draft-form')?.scrollIntoView({
      behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
    })
    document.getElementById('draft-title')?.focus({ preventScroll: true })
  })
}

function cancelEdit() {
  editingId.value = null
  instantSnapshot.value = null
  form.value = emptyForm()
}

async function submit(event: OwnEvent) {
  saving.value = true
  error.value = ''
  notice.value = ''
  try {
    await submitDraft(
      event.id,
      Boolean(confirmsAccuracy.value[event.id]),
      Boolean(confirmsRights.value[event.id]),
    )
    notice.value = 'Evento enviado a revisión. Todavía no aparece en la agenda.'
    await load()
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'No se pudo enviar a revisión.'
  } finally {
    saving.value = false
  }
}

async function discard() {
  if (!discarding.value) return
  saving.value = true
  error.value = ''
  try {
    await discardDraft(discarding.value.id)
    if (editingId.value === discarding.value.id) cancelEdit()
    discarding.value = null
    notice.value = 'Borrador descartado. Su historial se conserva.'
    await load(1)
  } catch (cause) {
    discarding.value = null
    error.value =
      cause instanceof Error ? cause.message : 'No se pudo descartar. Vuelve a intentar.'
  } finally {
    saving.value = false
  }
}
onMounted(() => {
  setPageMeta('Comparte un evento', 'Crea un borrador cultural y envíalo a revisión editorial.')
  void load()
})
</script>

<template>
  <section class="contribute-page flow-page" aria-labelledby="contribute-title">
    <div class="page-width">
      <header class="contribute-head">
        <p class="flow-kicker">Comparte cultura</p>
        <h1 id="contribute-title">Haz visible lo que sucede</h1>
        <p>
          Describe un evento público, presencial o en línea, desde cualquier lugar del mundo. La
          coordinación revisa cada aportación antes de publicarla.
        </p>
      </header>
      <RequestLoader v-if="loading" text="Cargando tu espacio…" />
      <div v-else-if="!user" class="flow-panel contribute-gate">
        <h2>Entra para compartir</h2>
        <p>Necesitas una cuenta para crear borradores y seguir su revisión.</p>
        <a class="flow-button" href="/cuenta/">Ir a mi cuenta</a>
      </div>
      <div v-else-if="!contributionsEnabled" class="flow-panel contribute-gate">
        <h2>Publicación en preparación</h2>
        <p>
          La contribución abrirá cuando estén listos el aviso de privacidad y los términos
          definitivos.
        </p>
      </div>
      <div v-else-if="!canContribute" class="flow-panel contribute-gate">
        <h2>Activa tu perfil difusor</h2>
        <p>Podrás guardar borradores y enviarlos al equipo editorial.</p>
        <button class="flow-button" type="button" :disabled="saving" @click="activate">
          Activar perfil difusor
        </button>
      </div>
      <template v-else>
        <div class="contribute-grid">
          <section class="contribute-list" aria-labelledby="drafts-title">
            <h2 id="drafts-title">Tus eventos</h2>
            <p v-if="events.length === 0">
              Aún no hay contribuciones en esta página. Prepara tu primer borrador en el formulario.
            </p>
            <p v-else class="flow-note">{{ contributionCount }} · Página {{ ownPage }}</p>
            <article v-for="event in events" :key="event.id" class="contribute-item">
              <span class="contribute-item__status">{{
                event.publication_status === 'draft'
                  ? 'Borrador'
                  : event.publication_status === 'in_review'
                    ? 'En revisión'
                    : event.publication_status === 'published'
                      ? 'Publicado'
                      : 'Archivado'
              }}</span>
              <p class="contribute-item__kind">
                {{
                  event.event_kind === 'festival'
                    ? 'Festival'
                    : event.event_kind === 'series'
                      ? 'Serie'
                      : 'Función'
                }}
                · {{ event.publisher_id ? 'Borrador de equipo' : 'A título personal' }}
              </p>
              <h3>{{ event.title }}</h3>
              <p>{{ event.summary }}</p>
              <template v-if="event.publication_status === 'draft'">
                <button type="button" class="contribute-link" @click="edit(event)">
                  Editar borrador
                </button>
                <button
                  type="button"
                  class="contribute-link"
                  :disabled="saving"
                  @click="discarding = event"
                >
                  Descartar borrador
                </button>
                <div class="contribute-confirm">
                  <label
                    ><input v-model="confirmsAccuracy[event.id]" type="checkbox" /> Confirmo que la
                    información es exacta y el evento es público.</label
                  >
                  <label
                    ><input v-model="confirmsRights[event.id]" type="checkbox" /> Confirmo que puedo
                    compartir este texto y los enlaces.</label
                  >
                  <button
                    type="button"
                    :disabled="saving || !confirmsAccuracy[event.id] || !confirmsRights[event.id]"
                    @click="submit(event)"
                  >
                    Enviar a revisión
                  </button>
                </div>
              </template>
              <a v-if="event.publication_status === 'published'" :href="`/eventos/${event.slug}/`"
                >Ver publicación</a
              >
            </article>
            <div v-if="ownPage > 1 || ownNext" class="flow-actions">
              <button
                class="flow-button flow-button--quiet"
                type="button"
                :disabled="ownPage === 1 || saving"
                @click="load(ownPage - 1)"
              >
                Anterior</button
              ><button
                class="flow-button flow-button--quiet"
                type="button"
                :disabled="!ownNext || saving"
                @click="load(ownPage + 1)"
              >
                Siguiente
              </button>
            </div>
          </section>
          <form id="draft-form" class="flow-form contribute-form" @submit.prevent="save">
            <h2>{{ editingId ? 'Editar borrador' : 'Nuevo evento' }}</h2>
            <p>
              Usa datos comprobables. Ningún borrador aparece públicamente antes de la revisión.
            </p>
            <fieldset>
              <legend>Autoría y representación</legend>
              <label for="draft-publisher"
                >Quién comparte esta información<select
                  id="draft-publisher"
                  v-model="form.publisherId"
                  :disabled="!!editingId"
                  :required="!user?.is_organizer"
                >
                  <option value="" :disabled="!user?.is_organizer">A título personal</option>
                  <option
                    v-for="team in teams.filter((t) => t.organization.verified)"
                    :key="team.id"
                    :value="team.organization.id"
                  >
                    {{ team.organization.name }}
                  </option>
                  <option
                    v-if="
                      editingId &&
                      form.publisherId &&
                      !teams.some((t) => t.organization.id === form.publisherId)
                    "
                    :value="form.publisherId"
                  >
                    Organización publicadora actual
                  </option>
                </select></label
              >
              <p class="flow-note">
                La organización publicadora se elige al crear. Compartir una fuente pública no
                otorga la representación de quien organiza.
              </p>
              <label for="draft-role"
                >Relación con el evento<select id="draft-role" v-model="form.contributionRole">
                  <option value="organizer">Lo organizo o represento a quien lo organiza</option>
                  <option value="public_source">Difundo una fuente pública</option>
                </select></label
              ><label v-if="!form.organizerId" for="draft-organizer-name"
                >Nombre real de quien organiza<input
                  id="draft-organizer-name"
                  v-model="form.externalOrganizerName"
                  required
                  maxlength="255"
              /></label>
              <div v-else class="flow-note">
                Esta ficha conserva su organizador verificado.
                <button class="contribute-link" type="button" @click="form.organizerId = ''">
                  Usar un nombre citado en la fuente
                </button>
              </div>
            </fieldset>
            <fieldset>
              <legend>El evento</legend>
              <label for="draft-kind"
                >Tipo de publicación<select id="draft-kind" v-model="form.eventKind">
                  <option value="occurrence">Función concreta</option>
                  <option value="series">Serie o ciclo</option>
                  <option value="festival">Festival</option>
                </select></label
              >
              <p class="flow-note">
                La agenda muestra funciones concretas. Una serie o festival agrupa las funciones que
                compartas después.
              </p>
              <label for="draft-parent"
                >Agrupación (opcional)<select id="draft-parent" v-model="form.parentId">
                  <option value="">Sin agrupación</option>
                  <option v-for="parent in parentChoices" :key="parent.id" :value="parent.id">
                    {{ parent.title }}
                  </option>
                  <option
                    v-if="form.parentId && !parentChoices.some((p) => p.id === form.parentId)"
                    :value="form.parentId"
                  >
                    Agrupación actual
                  </option>
                </select></label
              >
              <p class="flow-note">
                Se muestran las agrupaciones de la página actual de tus eventos. Puedes cambiar de
                página antes de empezar el borrador.
              </p>
              <label for="draft-title"
                >Nombre del evento
                <input id="draft-title" v-model="form.title" required maxlength="255"
              /></label>
              <label for="draft-summary"
                >Resumen <input id="draft-summary" v-model="form.summary" required maxlength="500"
              /></label>
              <label for="draft-description"
                >Descripción
                <textarea
                  id="draft-description"
                  v-model="form.description"
                  required
                  maxlength="10000"
                ></textarea>
              </label>
              <label for="draft-source"
                >Fuente oficial o pública
                <input
                  id="draft-source"
                  v-model="form.sourceUrl"
                  type="url"
                  required
                  placeholder="https://…"
              /></label>
              <fieldset class="contribute-categories">
                <legend>Categorías · hasta ocho</legend>
                <label v-for="category in categories" :key="category.id"
                  ><input
                    v-model="form.categoryIds"
                    type="checkbox"
                    :value="category.id"
                    :disabled="
                      form.categoryIds.length >= 8 && !form.categoryIds.includes(category.id)
                    "
                  />
                  {{ category.name }}</label
                >
              </fieldset>
            </fieldset>
            <fieldset>
              <legend>Cuándo y dónde</legend>
              <label for="draft-zone"
                >Zona horaria del evento
                <input
                  id="draft-zone"
                  v-model="form.timeZone"
                  list="time-zones"
                  required
                  autocomplete="off"
              /></label>
              <datalist id="time-zones">
                <option v-for="zone in zones" :key="zone" :value="zone" />
              </datalist>
              <label for="draft-start"
                >Inicio en esa zona
                <input id="draft-start" v-model="form.localStart" type="datetime-local" required
              /></label>
              <label for="draft-end"
                >Fin en esa zona (opcional)
                <input id="draft-end" v-model="form.localEnd" type="datetime-local"
              /></label>
              <p v-if="preview" class="contribute-preview" role="status">{{ preview }}</p>
              <label for="draft-mode"
                >Modalidad
                <select id="draft-mode" v-model="form.attendanceMode">
                  <option value="OfflineEventAttendanceMode">Presencial</option>
                  <option value="OnlineEventAttendanceMode">En línea</option>
                  <option value="MixedEventAttendanceMode">Híbrida</option>
                </select></label
              >
              <template v-if="isPhysical">
                <label for="draft-place"
                  >Nombre del lugar <input id="draft-place" v-model="form.placeName" required
                /></label>
                <label for="draft-address"
                  >Dirección <input id="draft-address" v-model="form.address"
                /></label>
                <div class="contribute-pair">
                  <label for="draft-locality"
                    >Ciudad <input id="draft-locality" v-model="form.locality" /></label
                  ><label for="draft-region"
                    >Región <input id="draft-region" v-model="form.region"
                  /></label>
                </div>
                <div class="contribute-pair">
                  <label for="draft-country"
                    >País (código de dos letras)
                    <input
                      id="draft-country"
                      v-model="form.countryCode"
                      required
                      minlength="2"
                      maxlength="2"
                      pattern="[A-Za-z]{2}"
                      placeholder="MX, FR, JP…" /></label
                  ><label for="draft-location-details"
                    >Indicaciones adicionales
                    <input id="draft-location-details" v-model="form.locationDetails"
                  /></label>
                </div>
                <div class="contribute-pair">
                  <label for="draft-lat"
                    >Latitud
                    <input
                      id="draft-lat"
                      v-model="form.latitude"
                      type="number"
                      step="any"
                      min="-90"
                      max="90"
                      required /></label
                  ><label for="draft-lon"
                    >Longitud
                    <input
                      id="draft-lon"
                      v-model="form.longitude"
                      type="number"
                      step="any"
                      min="-180"
                      max="180"
                      required
                  /></label>
                </div>
                <p class="flow-note">
                  Introduce las coordenadas del recinto para que aparezca en el mapa. No se limita
                  el país.
                </p>
              </template>
              <label v-if="hasOnline" for="draft-online"
                >Enlace para participar en línea
                <input
                  id="draft-online"
                  v-model="form.onlineUrl"
                  type="url"
                  required
                  placeholder="https://…"
              /></label>
            </fieldset>
            <fieldset>
              <legend>Información para participar</legend>
              <label for="draft-language"
                >Idioma del evento (opcional)<input
                  id="draft-language"
                  v-model="form.languageCode"
                  maxlength="35"
                  placeholder="es, en, fr…" /></label
              ><label for="draft-accessibility"
                >Accesibilidad y apoyos (opcional)<textarea
                  id="draft-accessibility"
                  v-model="form.accessibility"
                  maxlength="2000"
                  rows="3"
                />
              </label>
              <p class="flow-note">
                Describe sólo las condiciones que puedas comprobar en la fuente.
              </p>
            </fieldset>
            <fieldset>
              <legend>Acceso</legend>
              <label for="draft-admission"
                >Tipo de entrada
                <select id="draft-admission" v-model="form.admissionType">
                  <option value="free">Gratuita</option>
                  <option value="paid">Con costo</option>
                </select></label
              >
              <div v-if="form.admissionType === 'paid'" class="contribute-pair">
                <label for="draft-price"
                  >Precio
                  <input
                    id="draft-price"
                    v-model="form.price"
                    type="number"
                    min="0"
                    step="0.01"
                    required /></label
                ><label for="draft-currency"
                  >Moneda ISO
                  <input
                    id="draft-currency"
                    v-model="form.currency"
                    maxlength="3"
                    pattern="[A-Za-z]{3}"
                    required
                    placeholder="EUR"
                /></label>
              </div>
            </fieldset>
            <div class="flow-actions">
              <button class="flow-button" type="submit" :disabled="saving">
                <span>{{
                  saving ? 'Guardando…' : editingId ? 'Guardar cambios' : 'Guardar borrador'
                }}</span>
              </button>
              <button
                v-if="editingId"
                class="flow-button flow-button--quiet"
                type="button"
                @click="cancelEdit"
              >
                Cancelar edición
              </button>
            </div>
          </form>
        </div>
      </template>
      <p v-if="error" class="flow-error" role="alert">{{ error }}</p>
      <p v-if="notice" class="flow-status" role="status">{{ notice }}</p>
      <ConfirmAction
        :open="!!discarding"
        :title="`¿Descartar ${discarding?.title || 'este borrador'}?`"
        description="Dejará de aparecer entre tus contribuciones. Se conserva el historial; para recuperarlo tendrás que contactar a la coordinación."
        action="Descartar borrador"
        :busy="saving"
        @confirm="discard"
        @cancel="discarding = null"
      />
    </div>
  </section>
</template>

<style scoped>
.contribute-head {
  max-width: 62rem;
  margin-bottom: 3rem;
}
.contribute-head h1 {
  margin: 0;
  font: 600 clamp(2.8rem, 5.7vw, 5.8rem)/1.1 var(--display);
  letter-spacing: -0.065em;
}
.contribute-head > p:last-child {
  max-width: 43rem;
  color: var(--text-soft);
  font-size: 1.12rem;
  line-height: 1.65;
}
.contribute-gate {
  max-width: 38rem;
}
.contribute-gate h2,
.contribute-form h2,
.contribute-list h2 {
  margin: 0 0 1rem;
  font: 700 clamp(1.8rem, 3vw, 2.8rem)/1.1 var(--display);
}
.contribute-grid {
  display: grid;
  grid-template-columns: minmax(17rem, 0.75fr) minmax(0, 1.25fr);
  gap: clamp(2rem, 5vw, 6rem);
  align-items: start;
}
.contribute-list {
  position: sticky;
  top: 7rem;
  max-height: calc(100svh - 8rem);
  overflow: auto;
  padding-bottom: 0.5rem;
}
@media (max-width: 900px) {
  .contribute-list {
    max-height: none;
    overflow: visible;
  }
}
.contribute-item {
  padding: 1.4rem;
  margin-top: 1rem;
  border: 1px solid var(--line);
  border-radius: 1.2rem;
  background: var(--surface);
  min-width: 0;
}
.contribute-item__kind {
  font-size: 0.75rem;
  color: var(--text-soft);
}
.contribute-item h3 {
  overflow-wrap: anywhere;
}
.contribute-item h3 {
  margin: 0.4rem 0;
  font: 700 1.25rem/1.2 var(--display);
}
.contribute-item p {
  color: var(--text-soft);
  line-height: 1.5;
}
.contribute-item__status {
  color: var(--accent-ink);
  font-size: 0.8rem;
  font-weight: 700;
}
.contribute-item > .contribute-link {
  margin-inline-end: 1rem;
  margin-bottom: 0.5rem;
  min-height: 44px;
}
.contribute-link {
  padding: 0.4rem 0;
  border: 0;
  border-bottom: 1px solid currentColor;
  background: none;
  font-weight: 700;
}
.contribute-confirm {
  display: grid;
  gap: 0.8rem;
  margin-top: 1rem;
}
.contribute-confirm label,
.contribute-categories label {
  display: flex;
  gap: 0.6rem;
  align-items: start;
  font-size: 0.88rem;
  line-height: 1.5;
}
.contribute-confirm input,
.contribute-categories input {
  accent-color: var(--coral);
  width: 1.1rem;
  height: 1.1rem;
  min-height: 1.1rem;
  padding: 0;
  flex: none;
  margin-top: 0.2rem;
}
.contribute-confirm button {
  justify-self: start;
  padding: 0.7rem 1rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.5rem;
  background: var(--surface);
  font-weight: 700;
}
.contribute-confirm button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
.contribute-form {
  margin: 0;
  padding: clamp(1.4rem, 3vw, 3rem);
  border: 1px solid var(--line);
  border-radius: 1.5rem;
  background: var(--surface);
}
.contribute-form > p {
  margin: 0;
  color: var(--text-soft);
  line-height: 1.5;
}
.contribute-form fieldset {
  display: grid;
  gap: 1.1rem;
  min-width: 0;
  margin: 1rem 0 0;
  padding: 1.5rem 0;
  border: 0;
  border-top: 1px solid var(--line);
}
.contribute-form legend {
  padding: 0 0.4rem 0 0;
  font: 700 1.25rem var(--display);
}
.contribute-form fieldset fieldset {
  margin: 0;
  padding: 0;
  border: 0;
}
.contribute-form fieldset fieldset legend {
  font: 700 0.9rem var(--body);
}
.contribute-categories {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.contribute-categories legend {
  grid-column: 1 / -1;
}
.contribute-pair {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}
.contribute-preview {
  margin: 0;
  padding: 0.8rem;
  border-left: 3px solid var(--mint);
  background: color-mix(in srgb, var(--mint) 10%, transparent);
  font-size: 0.9rem;
}
@media (max-width: 900px) {
  .contribute-grid {
    grid-template-columns: 1fr;
  }
  .contribute-list {
    position: static;
  }
}
@media (max-width: 550px) {
  .contribute-pair,
  .contribute-categories {
    grid-template-columns: 1fr;
  }
}
</style>
