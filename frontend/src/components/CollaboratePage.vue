<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useGithub } from '../composables/useGithub'
import { githubDate, publicGithubLink, repository, repositoryUrl } from '../api/github'
import { communityTeam } from '../data/community'
import { setPageMeta } from '../api/pageMeta'
import CommunityComposer from './CommunityComposer.vue'
import CulturalShape from './CulturalShape.vue'
import RequestLoader from './RequestLoader.vue'
import GithubMark from './GithubMark.vue'
import {
  accountCapabilities,
  currentUser,
  RadarApiError,
  type AccountCapabilities,
} from '../api/radar'
const capabilities = ref<AccountCapabilities | null>(null),
  signedIn = ref(false),
  communityError = ref('')
async function loadCommunity() {
  communityError.value = ''
  const [features, session] = await Promise.allSettled([accountCapabilities(), currentUser()])
  if (features.status === 'fulfilled') capabilities.value = features.value
  else
    communityError.value =
      'No se pudo consultar la disponibilidad de aportaciones en Radar. Puedes continuar en GitHub.'
  if (session.status === 'fulfilled') signedIn.value = true
  else if (session.reason instanceof RadarApiError && [401, 403].includes(session.reason.status))
    signedIn.value = false
  else
    communityError.value =
      'No se pudo comprobar tu sesión para las aportaciones en Radar. Puedes reintentar o continuar en GitHub.'
}
const {
  issues,
  repo,
  releases,
  check,
  issuesState,
  repoState,
  releaseState,
  checkState,
  message,
  page,
  hasNext,
  state,
  auto,
  issuesAt,
  repoAt,
  resetAt,
  loadIssues,
  loadRepository,
} = useGithub()
const label = ref(''),
  query = ref(''),
  copied = ref(false),
  cloneError = ref(false)
const labels = computed(() =>
  [...new Set(issues.value.flatMap((issue) => issue.labels.map((item) => item.name)))].sort(),
)
const filtered = computed(() =>
  issues.value.filter(
    (issue) =>
      (!label.value || issue.labels.some((item) => item.name === label.value)) &&
      issue.title.toLocaleLowerCase('es').includes(query.value.toLocaleLowerCase('es')),
  ),
)
const suggestions = computed(() =>
  issues.value.filter((issue) => /^sugerencia:/i.test(issue.title)),
)
const proposals = computed(() => issues.value.filter((issue) => /^propuesta:/i.test(issue.title)))
const clone = `git clone https://github.com/${repository}.git`
function clearIssueFilters() {
  label.value = ''
  query.value = ''
}
function changeState() {
  label.value = ''
  query.value = ''
  void loadIssues(1)
}
function checkLabel() {
  if (!check.value) return 'Sin ejecuciones publicadas'
  return check.value.conclusion
    ? {
        success: 'Correcta',
        failure: 'Con errores',
        cancelled: 'Cancelada',
        skipped: 'Omitida',
        timed_out: 'Tiempo agotado',
        neutral: 'Neutral',
        action_required: 'Requiere atención',
      }[check.value.conclusion] || check.value.conclusion
    : check.value.status === 'in_progress'
      ? 'En curso'
      : check.value.status === 'queued'
        ? 'En cola'
        : check.value.status
}
async function copyClone() {
  try {
    await navigator.clipboard.writeText(clone)
    copied.value = true
    cloneError.value = false
  } catch {
    copied.value = false
    cloneError.value = true
    const input = document.getElementById('repo-clone') as HTMLInputElement | null
    input?.focus()
    input?.select()
  }
}
onMounted(() => {
  setPageMeta(
    'Colaborar',
    'Participa en Radar Cultural y CoAfina 2026, prepara propuestas y consulta las tareas reales del repositorio.',
  )
  void loadCommunity()
})
</script>

<template>
  <div class="collaborate">
    <header class="page-width collaborate__hero">
      <div>
        <p class="flow-kicker">Colaborar · Radar Community</p>
        <h1>Una agenda<br /><span>muchas manos</span></h1>
        <p>
          Una invitación a crear, probar y mejorar cómo compartimos la cultura. Encuentra una tarea
          o trae una idea.
        </p>
      </div>
      <div class="collaborate__hero-art" aria-hidden="true">
        <CulturalShape kind="book" /><CulturalShape kind="visual" />
      </div>
    </header>
    <nav class="page-width collaborate__nav" aria-label="Secciones de Colaborar">
      <a href="#coafina-2026">CoAfina 2026 <span aria-hidden="true">↘</span></a
      ><a href="#sugerencias">Sugerencias <span aria-hidden="true">↘</span></a
      ><a href="#propuestas">Propuestas <span aria-hidden="true">↘</span></a
      ><a href="#repositorio"><GithubMark />Repo Abierto <span aria-hidden="true">↘</span></a>
    </nav>
    <section
      id="coafina-2026"
      class="collaborate__section page-width"
      aria-labelledby="coafina-title"
    >
      <div class="collaborate__section-head">
        <div>
          <p class="flow-kicker">CoAfina 2026 · Reto 09</p>
          <h2 id="coafina-title">Conectar agendas<br />construir en comunidad</h2>
        </div>
        <p>
          El reto explora cómo publicar y compartir datos culturales entre agendas independientes.
          Podemos trabajar en publicación, intercambio de datos y experiencias de descubrimiento.
        </p>
      </div>
      <div class="collaborate__lanes">
        <article>
          <span>01</span>
          <h3>Publicación verificable</h3>
          <p>Información, fuentes y revisión para eventos públicos.</p>
        </article>
        <article>
          <span>02</span>
          <h3>Datos que viajan</h3>
          <p>Widgets, formatos abiertos y consumo de la API.</p>
        </article>
        <article>
          <span>03</span>
          <h3>Experiencias de descubrimiento</h3>
          <p>Agenda, mapa y accesibilidad en cada dispositivo.</p>
        </article>
      </div>
      <div
        class="github-issues"
        aria-labelledby="github-issues-title"
        :aria-busy="issuesState === 'loading'"
      >
        <div class="github-issues__heading">
          <div>
            <p class="flow-kicker">Trabajo abierto</p>
            <h3 id="github-issues-title">Tareas reales de GitHub</h3>
          </div>
          <div class="github-issues__actions">
            <button type="button" :disabled="issuesState === 'loading'" @click="loadIssues()">
              Actualizar tareas
            </button>
            <label><input v-model="auto" type="checkbox" />Actualizar automáticamente</label>
          </div>
        </div>
        <p class="collaborate__note">
          Consulta directa a GitHub cada dos minutos mientras esta página está visible.
          <span v-if="issuesAt"
            >Última consulta: {{ githubDate(new Date(issuesAt).toISOString()) }}.</span
          >
        </p>
        <div class="github-issues__filters">
          <div>
            <label for="issue-state">Estado</label
            ><select id="issue-state" v-model="state" @change="changeState">
              <option value="open">Abiertas</option>
              <option value="closed">Cerradas</option>
              <option value="all">Todas</option>
            </select>
          </div>
          <div>
            <label for="issue-label">Etiqueta de esta página</label
            ><select id="issue-label" v-model="label">
              <option value="">Todas las etiquetas</option>
              <option v-for="item in labels" :key="item">{{ item }}</option>
            </select>
          </div>
          <div>
            <label for="issue-query">Buscar en esta página</label
            ><input id="issue-query" v-model="query" type="search" maxlength="120" />
          </div>
        </div>
        <RequestLoader
          v-if="issuesState === 'loading' && !issues.length"
          text="Consultando tareas de GitHub"
        />
        <div v-if="issuesState === 'error'" class="collaborate__error" role="alert">
          <p>{{ message }}</p>
          <p v-if="resetAt">
            Próxima consulta disponible: {{ githubDate(new Date(resetAt).toISOString()) }}.
          </p>
          <a :href="`${repositoryUrl}/issues`" target="_blank" rel="noopener noreferrer"
            >Consultar tareas en GitHub ↗</a
          >
        </div>
        <ul v-if="filtered.length" class="github-issues__list">
          <li v-for="issue in filtered" :key="issue.id">
            <div class="github-issues__meta">
              <span>#{{ issue.number }}</span
              ><span>{{ issue.state === 'open' ? 'Abierta' : 'Cerrada' }}</span>
            </div>
            <h4>
              <a :href="publicGithubLink(issue.html_url)" target="_blank" rel="noopener noreferrer"
                >{{ issue.title }} <span aria-hidden="true">↗</span></a
              >
            </h4>
            <ul class="github-issues__tags" aria-label="Etiquetas">
              <li v-for="tag in issue.labels" :key="tag.name">
                {{ tag.name }}
              </li>
            </ul>
            <time :datetime="issue.updated_at"
              >Actualizada: {{ githubDate(issue.updated_at) }}</time
            >
          </li>
        </ul>
        <div v-else-if="issuesState === 'ready'" class="collaborate__empty">
          <p>
            {{
              issues.length
                ? 'No hay tareas en esta página con esos filtros.'
                : 'No hay tareas para este estado en la página consultada.'
            }}
          </p>
          <button v-if="query || label" type="button" @click="clearIssueFilters">
            Quitar filtros de esta página
          </button>
        </div>
        <nav class="github-issues__pages" aria-label="Páginas de tareas">
          <span>{{ filtered.length }} tareas visibles · Página {{ page }}</span
          ><button
            type="button"
            :disabled="page === 1 || issuesState === 'loading'"
            @click="loadIssues(page - 1)"
          >
            Anterior
          </button>
          <button
            type="button"
            :disabled="!hasNext || issuesState === 'loading'"
            @click="loadIssues(page + 1)"
          >
            Siguiente
          </button>
        </nav>
      </div>
      <details class="collaborate__team">
        <summary>Equipo documentado en la coordinación</summary>
        <ul>
          <li v-for="person in communityTeam" :key="person.name">
            <strong>{{ person.name }}</strong
            ><span>{{ person.role }}</span>
          </li>
        </ul>
        <p class="collaborate__note">La asesoría de mercadotecnia figura como provisional.</p>
      </details>
    </section>
    <section
      id="sugerencias"
      class="collaborate__section collaborate__band"
      aria-labelledby="suggestions-title"
    >
      <div class="page-width collaborate__compose-layout">
        <div>
          <p class="flow-kicker">Sugerencias</p>
          <h2 id="suggestions-title">Comparte<br />una sugerencia</h2>
          <p>
            Cuenta qué se puede mejorar en la agenda, el mapa o la experiencia. Revisa el texto y
            elige dónde compartirlo.
          </p>
          <p class="collaborate__note">
            Las tareas de GitHub conservan sus etiquetas y seguimiento. Las aportaciones guardadas
            en Radar pasan por revisión editorial antes de publicarse.
          </p>
          <div class="collaborate__recent">
            <h3>Sugerencias de la página consultada</h3>
            <ul v-if="suggestions.length">
              <li v-for="issue in suggestions" :key="issue.id">
                <a :href="publicGithubLink(issue.html_url)">{{ issue.title }}</a>
              </li>
            </ul>
            <p v-else class="collaborate__note">
              La página actual de GitHub no incluye tareas tituladas como sugerencias. Puedes
              preparar una con el formulario.
            </p>
          </div>
        </div>
        <CommunityComposer
          kind="suggestion"
          :native-available="typeof capabilities?.proposals_enabled === 'boolean'"
          :native-enabled="!!capabilities?.proposals_enabled"
          :signed-in="signedIn"
        />
      </div>
      <div v-if="communityError" class="page-width collaborate__note" role="alert">
        <p>{{ communityError }}</p>
        <button type="button" @click="loadCommunity">Reintentar consulta de Radar</button>
      </div>
    </section>
    <section
      id="propuestas"
      class="collaborate__section page-width"
      aria-labelledby="proposals-title"
    >
      <div class="collaborate__compose-layout">
        <div>
          <p class="flow-kicker">Propuestas</p>
          <h2 id="proposals-title">Prepara<br />una propuesta</h2>
          <p>
            Describe la necesidad, el resultado que buscas y las alternativas. Puedes enviarla a
            revisión en Radar cuando esté habilitado o continuar la conversación en GitHub.
          </p>
          <p class="collaborate__note">
            Para un reporte de seguridad, consulta
            <a :href="`${repositoryUrl}/security/policy`" target="_blank" rel="noopener noreferrer"
              >la política de seguridad del repositorio</a
            >
            y su canal privado.
          </p>
          <div class="collaborate__recent">
            <h3>Propuestas de la página consultada</h3>
            <ul v-if="proposals.length">
              <li v-for="issue in proposals" :key="issue.id">
                <a :href="publicGithubLink(issue.html_url)">{{ issue.title }}</a>
              </li>
            </ul>
            <p v-else class="collaborate__note">
              La página actual de GitHub no incluye tareas tituladas como propuestas. También puedes
              explorar todas las tareas abiertas.
            </p>
          </div>
        </div>
        <CommunityComposer
          kind="proposal"
          :native-available="typeof capabilities?.proposals_enabled === 'boolean'"
          :native-enabled="!!capabilities?.proposals_enabled"
          :signed-in="signedIn"
        />
      </div>
    </section>
    <section
      id="repositorio"
      class="collaborate__section collaborate__repository"
      aria-labelledby="repo-title"
    >
      <div class="page-width">
        <div class="collaborate__section-head">
          <div>
            <p class="flow-kicker">Repo Abierto</p>
            <h2 id="repo-title">El proyecto<br />a la vista</h2>
          </div>
          <div>
            <p>
              Actividad, versiones y verificaciones obtenidas de GitHub. Puedes explorar el código y
              las conversaciones del proyecto.
            </p>
            <button type="button" :disabled="repoState === 'loading'" @click="loadRepository">
              Actualizar repositorio
            </button>
          </div>
        </div>
        <RequestLoader v-if="repoState === 'loading' && !repo" text="Consultando el repositorio" />
        <div v-if="repoState === 'error'" class="collaborate__error" role="alert">
          <p>{{ message }}</p>
          <a :href="repositoryUrl" target="_blank" rel="noopener noreferrer"
            >Abrir repositorio en GitHub ↗</a
          >
        </div>
        <div v-if="repo" class="repository-overview">
          <div class="repository-overview__identity">
            <span>{{
              repo.archived ? 'Archivado' : repo.private ? 'Privado' : 'Repositorio público'
            }}</span>
            <h3>{{ repo.full_name }}</h3>
            <p v-if="repo.description">{{ repo.description }}</p>
            <a :href="repositoryUrl" target="_blank" rel="noopener noreferrer"
              >Explorar el código en GitHub ↗</a
            >
          </div>
          <dl>
            <div>
              <dt>Rama principal</dt>
              <dd>{{ repo.default_branch }}</dd>
            </div>
            <div>
              <dt>Estrellas</dt>
              <dd>{{ repo.stargazers_count.toLocaleString('es-MX') }}</dd>
            </div>
            <div>
              <dt>Forks</dt>
              <dd>{{ repo.forks_count.toLocaleString('es-MX') }}</dd>
            </div>
            <div>
              <dt>Issues y PR abiertos</dt>
              <dd>{{ repo.open_issues_count.toLocaleString('es-MX') }}</dd>
            </div>
            <div>
              <dt>Último envío de cambios</dt>
              <dd>{{ githubDate(repo.pushed_at) }}</dd>
            </div>
          </dl>
        </div>
        <p v-if="repoAt" class="collaborate__note">
          Última consulta del repositorio: {{ githubDate(new Date(repoAt).toISOString()) }}. Se
          actualiza cada diez minutos con las actualizaciones automáticas activas.
        </p>
        <div class="repository-panels">
          <section>
            <h3>Versiones publicadas</h3>
            <p v-if="releaseState === 'loading'" role="status">Consultando versiones…</p>
            <p v-else-if="releaseState === 'error'">
              No se pudieron consultar las versiones. Usa Actualizar repositorio para reintentar.
            </p>
            <ul v-else-if="releases.length">
              <li v-for="release in releases" :key="release.id">
                <a
                  :href="publicGithubLink(release.html_url)"
                  target="_blank"
                  rel="noopener noreferrer"
                  ><strong>{{ release.name || release.tag_name }}</strong
                  ><span
                    >{{ release.tag_name }} · {{ release.prerelease ? 'Previa' : 'Release' }}</span
                  ></a
                ><time v-if="release.published_at" :datetime="release.published_at">{{
                  githubDate(release.published_at)
                }}</time>
              </li>
            </ul>
            <p v-else>No hay releases publicadas en GitHub.</p>
          </section>
          <section>
            <h3>Última verificación registrada</h3>
            <p v-if="checkState === 'loading'" role="status">Consultando verificaciones…</p>
            <p v-else-if="checkState === 'error'">
              GitHub no permitió consultar esta información. Puedes abrir las verificaciones en el
              repositorio.
            </p>
            <template v-else-if="check">
              <p class="repository-panels__status">{{ checkLabel() }}</p>
              <a :href="publicGithubLink(check.html_url)" target="_blank" rel="noopener noreferrer"
                >{{ check.name }} ↗</a
              >
              <p class="collaborate__note">
                {{ githubDate(check.updated_at) }} · Es el estado de esa ejecución; no acredita
                estos cambios locales.
              </p>
            </template>
            <p v-else>No hay ejecuciones publicadas para mostrar.</p>
            <a :href="`${repositoryUrl}/actions`" target="_blank" rel="noopener noreferrer"
              >Ver verificaciones en GitHub ↗</a
            >
          </section>
        </div>
        <div class="repository-clone">
          <label for="repo-clone">Clonar el repositorio público</label>
          <div>
            <input
              id="repo-clone"
              :value="clone"
              readonly
              spellcheck="false"
              @focus="($event.target as HTMLInputElement).select()"
            /><button type="button" @click="copyClone">
              {{ copied ? 'Comando copiado' : 'Copiar comando' }}
            </button>
          </div>
        </div>
        <p v-if="cloneError" role="status" class="collaborate__note">
          No se pudo copiar. El comando está seleccionado: cópialo manualmente.
        </p>
        <p class="collaborate__note">
          La licencia del software sigue pendiente de aprobación en
          <a :href="`${repositoryUrl}/issues/4`">la decisión de licencia</a>. Que el repositorio sea
          público no concede por sí solo permisos de reutilización. Las dependencias y los datos
          conservan sus licencias.
        </p>
      </div>
    </section>
  </div>
</template>

<style src="../styles/collaborate.css"></style>
