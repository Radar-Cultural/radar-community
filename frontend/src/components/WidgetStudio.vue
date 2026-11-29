<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import {
  currentUser,
  requestJson,
  type PaginatedResponse,
  listCategories,
  listEvents,
  listOrganizations,
  listOwnEvents,
  searchPlaces,
  type CulturalCategory,
  type CulturalEvent,
  type CulturalOrganization,
  type CulturalPlace,
  type CurrentUser,
  type OwnEvent,
} from '../api/radar'
import { formatEventDate } from '../api/formatDate'
import { setPageMeta } from '../api/pageMeta'
import { widgetDefaults, widgetUrl, type WidgetConfig } from '../api/widgetConfig'
import CulturalShape from './CulturalShape.vue'

const config = reactive<WidgetConfig>({ ...widgetDefaults })
const applied = ref<WidgetConfig>({ ...widgetDefaults })
const scope = ref<'all' | 'organization' | 'selection' | 'mine'>('all')
const categories = ref<CulturalCategory[]>([])
const organizations = ref<CulturalOrganization[]>([])
const places = ref<CulturalPlace[]>([])
const choices = ref<Array<CulturalEvent | OwnEvent>>([])
const chosen = ref<string[]>([])
const user = ref<CurrentUser | null>(null)
const catalogError = ref('')
const selectionState = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
const selectionPage = ref(1)
const selectionNext = ref(false)
const organizationQuery = ref('')
const organizationState = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
const placeQuery = ref('')
const placeState = ref<'idle' | 'loading' | 'ready' | 'error'>('idle')
const copied = ref(false)
const copyFailed = ref(false)
const error = ref('')
const message = ref('')
const previewWidth = ref<'wide' | 'mobile'>('wide')
const previewKey = ref(0)
const codeElement = ref<HTMLTextAreaElement | null>(null)
const height = ref(760)
const request = new AbortController()
let selectionRequest: AbortController | null = null
let alive = true
const embedUrl = computed(() => widgetUrl(applied.value))
const iframeCode = computed(
  () =>
    `<iframe src="${embedUrl.value.replaceAll('&', '&amp;')}" title="Agenda cultural de Radar" loading="lazy" sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox" allow="fullscreen; geolocation 'none'; camera 'none'; microphone 'none'" referrerpolicy="strict-origin-when-cross-origin" style="display:block;width:100%;max-width:100%;height:${height.value}px;border:0"></iframe>`,
)

async function loadCatalogs() {
  catalogError.value = ''
  const results = await Promise.allSettled([
    listCategories(1, request.signal),
    listOrganizations(request.signal),
  ])
  if (!alive) return
  if (results[0].status === 'fulfilled') categories.value = results[0].value.results
  if (results[1].status === 'fulfilled') {
    organizations.value = results[1].value.results
    organizationState.value = 'ready'
  }
  if (results.some((result) => result.status === 'rejected'))
    catalogError.value =
      'No pudimos cargar todos los filtros. Puedes reintentar o usar la búsqueda por texto.'
}
async function findOrganizations() {
  organizationState.value = 'loading'
  try {
    const data = await requestJson<PaginatedResponse<CulturalOrganization>>(
      `/organizations/?q=${encodeURIComponent(organizationQuery.value)}&page_size=20`,
      request.signal,
      'omit',
    )
    if (alive) {
      organizations.value = data.results
      organizationState.value = 'ready'
    }
  } catch {
    if (alive) organizationState.value = 'error'
  }
}
function changeScope() {
  chosen.value = []
  choices.value = []
  selectionState.value = 'idle'
  config.organizer = ''
  error.value = ''
  if (scope.value === 'selection' || (scope.value === 'mine' && user.value?.is_organizer))
    void loadChoices(1)
}
async function loadChoices(page = 1) {
  selectionRequest?.abort()
  const current = new AbortController()
  selectionRequest = current
  selectionState.value = 'loading'
  try {
    const data =
      scope.value === 'mine'
        ? await listOwnEvents(page)
        : await listEvents(
            {
              q: config.q,
              category: config.category,
              organizer: config.organizer,
              place: config.place,
              not_finished_at: new Date().toISOString(),
              to: new Date(Date.now() + config.days * 86400000).toISOString(),
              page_size: 20,
              page,
              ordering: 'starts_at',
              status: 'EventScheduled',
            },
            current.signal,
          )
    if (!alive || current.signal.aborted) return
    const records =
      scope.value === 'mine'
        ? (data.results as OwnEvent[]).filter((event) => event.publication_status === 'published')
        : data.results
    choices.value = page === 1 ? records : [...choices.value, ...records]
    selectionPage.value = page
    selectionNext.value = Boolean(data.next)
    selectionState.value = 'ready'
  } catch {
    if (alive && !current.signal.aborted) selectionState.value = 'error'
  }
}
function toggleChoice(id: string) {
  if (chosen.value.includes(id)) chosen.value = chosen.value.filter((value) => value !== id)
  else if (chosen.value.length < 12) chosen.value.push(id)
  else error.value = 'Puedes seleccionar hasta doce eventos.'
}
async function findPlace() {
  placeState.value = 'loading'
  try {
    const data = await searchPlaces(placeQuery.value, request.signal)
    if (alive) {
      places.value = data.results
      placeState.value = 'ready'
    }
  } catch {
    if (alive) placeState.value = 'error'
  }
}
function selectPlace(place: CulturalPlace) {
  config.place = place.id
  placeQuery.value = [place.name, place.locality, place.country_code].filter(Boolean).join(' · ')
  places.value = []
  placeState.value = 'idle'
}
function clearPlace() {
  config.place = ''
  placeQuery.value = ''
}
function apply() {
  error.value = ''
  copied.value = false
  copyFailed.value = false
  if (scope.value === 'organization' && !config.organizer) {
    error.value = 'Elige una organización para filtrar sus eventos.'
    return
  }
  if ((scope.value === 'selection' || scope.value === 'mine') && !chosen.value.length) {
    error.value = 'Selecciona al menos una publicación aprobada.'
    return
  }
  applied.value = {
    ...config,
    organizer: scope.value === 'organization' ? config.organizer : '',
    event_ids: scope.value === 'selection' || scope.value === 'mine' ? chosen.value.join(',') : '',
  }
  previewKey.value += 1
  message.value = 'Vista previa y código actualizados con la misma configuración.'
}
async function copy() {
  copied.value = false
  copyFailed.value = false
  try {
    await navigator.clipboard.writeText(iframeCode.value)
    copied.value = true
  } catch {
    copyFailed.value = true
    codeElement.value?.focus()
    codeElement.value?.select()
  }
}
function reset() {
  Object.assign(config, widgetDefaults)
  scope.value = 'all'
  chosen.value = []
  placeQuery.value = ''
  apply()
}
watch(user, (value) => {
  if (scope.value === 'mine' && value?.is_organizer) void loadChoices(1)
})
onMounted(() => {
  setPageMeta('Crea un widget', 'Configura una agenda o mapa cultural para incrustar en tu sitio.')
  void loadCatalogs()
  void currentUser()
    .then((value) => {
      if (alive) user.value = value
    })
    .catch(() => {})
})
onUnmounted(() => {
  alive = false
  request.abort()
  selectionRequest?.abort()
})
</script>

<template>
  <section class="widget-workshop" aria-labelledby="widget-title">
    <div class="page-width">
      <header class="widget-workshop__heading">
        <div>
          <p class="flow-kicker">Datos abiertos en tu sitio</p>
          <h1 id="widget-title">Una ventana<br /><span>a la cultura</span></h1>
        </div>
        <p>
          Elige qué mostrar y cómo se ve. La agenda se conecta al catálogo público de Radar; cada
          evento conserva su fuente.
        </p>
        <CulturalShape kind="visual" class="widget-workshop__art" />
      </header>
      <div class="widget-workshop__layout">
        <form class="widget-workshop__form" @submit.prevent="apply">
          <fieldset>
            <legend><span>01</span> Contenido</legend>
            <label for="widget-kind">Qué quieres mostrar</label
            ><select id="widget-kind" v-model="config.type">
              <option value="agenda">Agenda de eventos</option>
              <option value="map">Mapa y agenda</option>
            </select>
            <label for="widget-scope">Qué eventos incluir</label
            ><select id="widget-scope" v-model="scope" @change="changeScope">
              <option value="all">Catálogo público</option>
              <option value="organization">Una organización verificada</option>
              <option value="selection">Elegir eventos concretos</option>
              <option value="mine">Mis publicaciones aprobadas</option>
            </select>
            <template v-if="scope === 'organization'">
              <label for="widget-org-search">Buscar organización por nombre</label>
              <div class="widget-workshop__search">
                <input
                  id="widget-org-search"
                  v-model="organizationQuery"
                  type="search"
                  maxlength="120"
                />
                <button
                  type="button"
                  :disabled="organizationState === 'loading'"
                  @click="findOrganizations"
                >
                  Buscar
                </button>
              </div>
              <p v-if="organizationState === 'loading'" role="status">Buscando organizaciones…</p>
              <p v-else-if="organizationState === 'error'" role="alert">
                No pudimos buscar organizaciones. Inténtalo de nuevo.
              </p>
              <p v-else-if="organizationState === 'ready' && !organizations.length">
                No hay organizaciones verificadas para esta búsqueda.
              </p>
              <label for="widget-organizer">Organización</label>
              <select id="widget-organizer" v-model="config.organizer">
                <option value="">Selecciona una organización</option>
                <option v-for="item in organizations" :key="item.id" :value="item.slug">
                  {{ item.name }}
                </option>
              </select>
              <p class="widget-workshop__hint">
                Incluye sus eventos públicos presentes y futuros que cumplan tus filtros.
              </p>
            </template>
            <template v-if="scope === 'mine' && !user">
              <p class="widget-workshop__hint">
                Inicia sesión para elegir tus publicaciones aprobadas. Los borradores no aparecen en
                el widget.
              </p>
              <a class="widget-workshop__link" href="/cuenta/">Entrar a mi cuenta ↗</a>
            </template>
            <p v-if="scope === 'mine' && user && !user.is_organizer" class="widget-workshop__hint">
              Activa tu perfil difusor en <a href="/cuenta/">Mi cuenta</a> para preparar
              publicaciones culturales.
            </p>
            <label for="widget-q">Buscar por texto</label
            ><input
              id="widget-q"
              v-model="config.q"
              type="search"
              maxlength="120"
              placeholder="Título o contenido del evento"
            />
            <div class="widget-workshop__pair">
              <div>
                <label for="widget-category">Disciplina</label
                ><select id="widget-category" v-model="config.category">
                  <option value="">Todas</option>
                  <option v-for="item in categories" :key="item.id" :value="item.slug">
                    {{ item.name }}
                  </option>
                </select>
              </div>
              <div>
                <label for="widget-mode">Modalidad</label
                ><select id="widget-mode" v-model="config.mode">
                  <option value="">Todas</option>
                  <option value="OfflineEventAttendanceMode">Presencial</option>
                  <option value="OnlineEventAttendanceMode">En línea</option>
                  <option value="MixedEventAttendanceMode">Híbrida</option>
                </select>
              </div>
            </div>
            <p v-if="catalogError" class="widget-workshop__hint" role="alert">
              {{ catalogError }}
              <button type="button" @click="loadCatalogs">Reintentar filtros</button>
            </p>
            <div class="widget-workshop__pair">
              <div>
                <label for="widget-limit">Máximo de eventos</label
                ><input
                  id="widget-limit"
                  v-model.number="config.limit"
                  type="number"
                  min="1"
                  max="12"
                  required
                />
              </div>
              <div>
                <label for="widget-days">Próximos días</label
                ><input
                  id="widget-days"
                  v-model.number="config.days"
                  type="number"
                  min="1"
                  max="90"
                  required
                />
              </div>
            </div>
            <details class="widget-workshop__place">
              <summary>Filtrar por recinto</summary>
              <label for="widget-place">Recinto del catálogo</label>
              <div class="widget-workshop__search">
                <input
                  id="widget-place"
                  v-model="placeQuery"
                  type="search"
                  maxlength="120"
                /><button type="button" :disabled="placeState === 'loading'" @click="findPlace">
                  Buscar
                </button>
              </div>
              <p v-if="placeState === 'loading'" role="status">Buscando recintos…</p>
              <p v-if="placeState === 'error'" role="alert">
                No pudimos buscar recintos. Inténtalo de nuevo.
              </p>
              <p v-if="placeState === 'ready' && !places.length">
                No hay recintos para esta búsqueda.
              </p>
              <ul v-if="places.length">
                <li v-for="place in places" :key="place.id">
                  <button type="button" @click="selectPlace(place)">
                    {{ place.name }} · {{ place.country_code }}
                  </button>
                </li>
              </ul>
              <button v-if="config.place" type="button" @click="clearPlace">
                Quitar filtro de recinto
              </button>
            </details>
            <div
              v-if="scope === 'selection' || (scope === 'mine' && user?.is_organizer)"
              class="widget-workshop__selection"
            >
              <div>
                <strong>{{ chosen.length }} de 12 seleccionados</strong
                ><button type="button" @click="loadChoices(1)">Buscar eventos</button>
              </div>
              <p class="widget-workshop__hint">
                La selección es fija. Para añadir futuras publicaciones, actualiza el código. Los
                filtros y las retiradas se revalidan al cargar.
              </p>
              <p v-if="selectionState === 'loading'" role="status">Cargando publicaciones…</p>
              <p v-else-if="selectionState === 'error'" role="alert">
                No pudimos cargar las publicaciones. Usa Buscar eventos para reintentar.
              </p>
              <p v-else-if="selectionState === 'ready' && !choices.length">
                No hay publicaciones aprobadas disponibles en esta página.
              </p>
              <ul>
                <li v-for="event in choices" :key="event.id">
                  <label
                    ><input
                      type="checkbox"
                      :checked="chosen.includes(event.id)"
                      :disabled="!chosen.includes(event.id) && chosen.length >= 12"
                      @change="toggleChoice(event.id)"
                    /><span
                      >{{ event.title
                      }}<small>{{
                        formatEventDate(event.starts_at, event.time_zone, 'long')
                      }}</small></span
                    ></label
                  >
                </li>
              </ul>
              <button v-if="selectionNext" type="button" @click="loadChoices(selectionPage + 1)">
                Más publicaciones
              </button>
            </div>
          </fieldset>
          <fieldset>
            <legend><span>02</span> Apariencia</legend>
            <div class="widget-workshop__pair">
              <div>
                <label for="widget-layout">Presentación</label
                ><select id="widget-layout" v-model="config.layout">
                  <option value="list">Lista</option>
                  <option value="grid">Tarjetas</option>
                </select>
              </div>
              <div>
                <label for="widget-theme">Tema</label
                ><select
                  id="widget-theme"
                  v-model="config.theme"
                  aria-describedby="widget-theme-help"
                >
                  <option value="auto">Del dispositivo</option>
                  <option value="light">Claro</option>
                  <option value="dark">Oscuro</option>
                </select>
                <p id="widget-theme-help" class="widget-workshop__hint">
                  El tema del widget es independiente de esta página. «Del dispositivo» sigue la
                  preferencia del sistema; elige «Oscuro» para mantenerlo oscuro en tu sitio.
                </p>
              </div>
            </div>
            <div class="widget-workshop__pair">
              <div>
                <label for="widget-accent">Acento decorativo</label
                ><select id="widget-accent" v-model="config.accent">
                  <option value="coral">Coral</option>
                  <option value="wine">Vino</option>
                  <option value="amber">Ámbar</option>
                </select>
              </div>
              <div>
                <label for="widget-corners">Bordes</label
                ><select id="widget-corners" v-model="config.corners">
                  <option value="round">Redondos</option>
                  <option value="soft">Suaves</option>
                </select>
              </div>
            </div>
            <label for="widget-density">Espaciado</label
            ><select id="widget-density" v-model="config.density">
              <option value="comfortable">Amplio</option>
              <option value="compact">Compacto</option>
            </select>
            <label class="widget-workshop__check"
              ><input v-model="config.images" type="checkbox" />Mostrar imágenes con créditos y
              licencia</label
            >
            <p class="widget-workshop__hint">
              Las imágenes son opcionales y se consultan al servidor indicado por el evento.
            </p>
            <label class="widget-workshop__check"
              ><input v-model="config.summary" type="checkbox" />Mostrar resumen de los
              eventos</label
            >
          </fieldset>
          <div class="widget-workshop__apply">
            <button class="flow-button" type="submit">
              Actualizar vista previa <span aria-hidden="true">↗</span>
            </button>
            <button type="button" @click="reset">Restablecer</button>
          </div>
          <p v-if="error" class="flow-error" role="alert">{{ error }}</p>
          <p class="widget-workshop__hint" aria-live="polite">{{ message }}</p>
        </form>
        <div class="widget-workshop__output">
          <section class="widget-workshop__preview" aria-labelledby="preview-title">
            <div class="widget-workshop__preview-head">
              <div>
                <p class="flow-kicker">Así se verá</p>
                <h2 id="preview-title">Vista previa</h2>
              </div>
              <div
                class="widget-workshop__viewport"
                role="group"
                aria-label="Ancho de vista previa"
              >
                <button
                  type="button"
                  :aria-pressed="previewWidth === 'wide'"
                  @click="previewWidth = 'wide'"
                >
                  Adaptable
                </button>
                <button
                  type="button"
                  :aria-pressed="previewWidth === 'mobile'"
                  @click="previewWidth = 'mobile'"
                >
                  Móvil
                </button>
              </div>
            </div>
            <div
              class="widget-workshop__frame"
              :class="{ 'widget-workshop__frame--mobile': previewWidth === 'mobile' }"
            >
              <iframe
                :key="previewKey"
                :src="embedUrl"
                title="Vista previa del widget cultural"
                :style="{ height: `${height}px` }"
                sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox"
                allow="fullscreen; geolocation 'none'; camera 'none'; microphone 'none'"
                referrerpolicy="strict-origin-when-cross-origin"
              />
            </div>
            <p class="widget-workshop__hint">
              Contenido real del catálogo público. El widget tiene desplazamiento vertical si su
              contenido supera la altura elegida.
            </p>
          </section>
          <section class="widget-workshop__code" aria-labelledby="widget-code-title">
            <p class="flow-kicker">03 · Llevarlo a tu sitio</p>
            <h2 id="widget-code-title">Copia e incrusta</h2>
            <label for="widget-height">Altura del iframe · {{ height }} px</label
            ><input
              id="widget-height"
              v-model.number="height"
              type="range"
              min="400"
              max="1200"
              step="40"
            /><label for="widget-code">Código HTML</label
            ><textarea
              id="widget-code"
              ref="codeElement"
              :value="iframeCode"
              readonly
              rows="6"
              spellcheck="false"
              @focus="codeElement?.select()"
            />
            <div class="widget-workshop__code-actions">
              <button class="flow-button" type="button" @click="copy">
                {{ copied ? 'Código copiado' : 'Copiar código' }}
              </button>
              <a :href="embedUrl" target="_blank" rel="noopener noreferrer">Abrir widget ↗</a>
            </div>
            <p v-if="copyFailed" role="status" class="widget-workshop__hint">
              No se pudo usar el portapapeles. El código está seleccionado para que lo copies
              manualmente.
            </p>
            <p class="widget-workshop__hint">
              Tu página debe permitir iframes y los permisos indicados. No incluye claves ni datos
              privados. Se actualiza al cargar y conserva la atribución a las fuentes.
            </p>
          </section>
          <aside class="widget-workshop__connect">
            <CulturalShape kind="book" />
            <div>
              <p class="flow-kicker">Un intercambio en dos direcciones</p>
              <h2>Tu sitio también puede aportar</h2>
              <p>
                El envío de propuestas desde otros sitios está en diseño. Requiere una conexión
                autorizada y revisión antes de publicar.
              </p>
              <a href="/cuenta/#conectar-sitio">Ver el estado en mi cuenta ↗</a
              ><a
                href="https://github.com/Radar-Cultural/radar-community/issues/21"
                target="_blank"
                rel="noopener noreferrer"
                >Seguir el trabajo de integración ↗</a
              >
            </div>
          </aside>
        </div>
      </div>
    </div>
  </section>
</template>

<style src="../styles/widgets.css"></style>
