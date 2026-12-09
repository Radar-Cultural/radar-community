<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { t } from '../i18n'
import { searchOrganizations } from '../api/organizations'
import type { CulturalOrganization } from '../api/radar'
import { setPageMeta } from '../api/pageMeta'
import RequestLoader from './RequestLoader.vue'
const params = new URLSearchParams(location.search)
const query = ref(params.get('q') || '')
const page = ref(
  /^\d{1,6}$/.test(params.get('page') || '') ? Math.max(1, Number(params.get('page'))) : 1,
)
const applied = ref(query.value)
const organizations = ref<CulturalOrganization[]>([])
const total = ref(0),
  hasNext = ref(false)
const state = ref<'loading' | 'ready' | 'error'>('loading')
const message = ref('')
const resultHeading = ref<HTMLElement | null>(null)
let request: AbortController | undefined
async function load(number = 1, focus = true) {
  request?.abort()
  const current = new AbortController()
  request = current
  state.value = 'loading'
  message.value = ''
  try {
    const data = await searchOrganizations(applied.value, number, current.signal)
    if (current.signal.aborted) return
    organizations.value = data.results
    total.value = data.count
    hasNext.value = !!data.next
    page.value = number
    state.value = 'ready'
    const url = new URL(location.href)
    url.search = new URLSearchParams({
      ...(applied.value ? { q: applied.value } : {}),
      ...(number > 1 ? { page: String(number) } : {}),
    }).toString()
    history.replaceState(null, '', url)
    await nextTick()
    if (focus) resultHeading.value?.focus()
  } catch (cause) {
    if (!current.signal.aborted) {
      state.value = 'error'
      message.value =
        cause instanceof Error ? cause.message : t('No pudimos consultar las organizaciones.')
    }
  }
}
function clearSearch() {
  query.value = ''
  apply()
}
function apply() {
  applied.value = query.value.trim()
  void load()
}
onMounted(() => {
  setPageMeta(
    'Organizaciones culturales',
    'Conoce organizaciones verificadas y consulta la programación que organizan o difunden en Radar Cultural.',
  )
  void load(page.value, false)
})
onUnmounted(() => request?.abort())
</script>
<template>
  <article class="organizations page-width" aria-labelledby="organizations-title">
    <header class="organizations__intro">
      <div>
        <p class="organizations__kicker">{{ t('La cultura se construye en comunidad') }}</p>
        <h1 id="organizations-title">{{ t('Organizaciones culturales') }}</h1>
      </div>
      <div>
        <p>
          {{
            t(
              'Conoce organizaciones verificadas y consulta la programación que organizan o difunden en Radar Cultural.',
            )
          }}
        </p>
        <p class="organizations__note">
          {{ t('Consulta quién organiza cada evento y quién comparte su información.') }}
        </p>
        <a href="/cuenta/#equipos">{{ t('Colabora con un equipo') }} ↗</a>
      </div>
    </header>
    <form class="organizations__search" @submit.prevent="apply">
      <label for="organizations-query"
        >{{ t('Buscar organizaciones')
        }}<input
          id="organizations-query"
          v-model="query"
          type="search"
          maxlength="120"
          :placeholder="t('Nombre o descripción')" /></label
      ><button type="submit">{{ t('Buscar') }}</button>
    </form>
    <RequestLoader v-if="state === 'loading'" text="Consultando organizaciones…" />
    <section v-else-if="state === 'error'" class="organizations__empty" role="alert">
      <h2>{{ t('No pudimos consultar las organizaciones.') }}</h2>
      <p>{{ t(message) }}</p>
      <button type="button" @click="load(page)">{{ t('Volver a intentar') }}</button>
    </section>
    <section v-else aria-labelledby="organizations-results">
      <h2 id="organizations-results" ref="resultHeading" tabindex="-1" class="organizations__count">
        {{ total }} {{ t(total === 1 ? 'organización verificada' : 'organizaciones verificadas') }}
      </h2>
      <div v-if="organizations.length" class="organizations__list">
        <article
          v-for="organization in organizations"
          :key="organization.id"
          class="organization-card"
        >
          <div>
            <p class="organizations__kicker">{{ t('Organización verificada') }}</p>
            <h3>
              <a :href="organization.public_url">{{ organization.name }}</a>
            </h3>
            <p v-if="organization.description">{{ organization.description }}</p>
          </div>
          <a :href="organization.public_url" class="organization-card__link"
            >{{ t('Ver programación') }} <span aria-hidden="true">↗</span
            ><span class="sr-only"> · {{ organization.name }}</span></a
          >
        </article>
      </div>
      <div v-else class="organizations__empty">
        <h3>{{ t('No hay organizaciones para esta búsqueda') }}</h3>
        <p>{{ t('Prueba otro nombre. Sólo se muestran perfiles verificados.') }}</p>
        <button v-if="applied" type="button" @click="clearSearch">
          {{ t('Limpiar búsqueda') }}
        </button>
      </div>
      <nav
        v-if="page > 1 || hasNext"
        class="organizations__pagination"
        :aria-label="t('Paginación de organizaciones')"
      >
        <button :disabled="page === 1" @click="load(page - 1)">← {{ t('Anterior') }}</button
        ><span>{{ t('Página') }} {{ page }}</span
        ><button :disabled="!hasNext" @click="load(page + 1)">{{ t('Siguiente') }} →</button>
      </nav>
    </section>
  </article>
</template>
<style scoped>
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
  border: 0;
}
.organizations {
  padding-block: clamp(3rem, 6vw, 6rem) 6rem;
}
.organizations__intro {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.8fr);
  gap: clamp(2rem, 6vw, 6rem);
  align-items: end;
  margin-bottom: 3rem;
}
.organizations__intro h1 {
  font: 600 clamp(2.5rem, 5.7vw, 5.7rem)/1.06 var(--display);
  letter-spacing: -0.06em;
  margin: 0.8rem 0 0;
  overflow-wrap: anywhere;
}
.organizations__intro p {
  line-height: 1.7;
}
.organizations__intro > div > p:not(.organizations__kicker) {
  color: var(--text-soft);
}
.organizations__note {
  font-size: 0.85rem;
}
.organizations__intro a {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  color: var(--accent-ink);
  font-weight: 650;
}
.organizations__kicker {
  color: var(--accent-ink);
  font-size: 0.78rem;
  font-weight: 700;
}
.organizations__search {
  display: flex;
  align-items: end;
  gap: 1rem;
  margin-block: 2rem 3rem;
}
.organizations__search label {
  display: grid;
  gap: 0.6rem;
  flex: 1;
  max-width: 40rem;
  font-size: 0.85rem;
  font-weight: 650;
}
.organizations input {
  min-width: 0;
  width: 100%;
  min-height: 48px;
  padding: 0.8rem 1rem;
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--line-strong);
  border-radius: 0.65rem;
  font: inherit;
}
.organizations button {
  min-height: 48px;
  padding: 0.75rem 1.2rem;
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--line-strong);
  border-radius: 0.65rem;
  font: inherit;
  font-weight: 650;
}
.organizations button:disabled {
  opacity: 0.5;
  cursor: default;
}
.organizations__count {
  width: fit-content;
  font-size: 1rem;
  font-weight: 550;
  color: var(--text-soft);
  margin-bottom: 1.5rem;
}
.organizations__count:focus {
  outline: 2px solid var(--focus-ring);
  outline-offset: 4px;
}
.organization-card {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 2rem;
  align-items: center;
  padding: 2rem 0;
  border-top: 1px solid var(--line);
}
.organization-card h3 {
  font: 600 clamp(1.4rem, 2.5vw, 2.4rem)/1.2 var(--display);
  letter-spacing: -0.035em;
  margin: 0.75rem 0;
  overflow-wrap: anywhere;
}
.organization-card h3 a {
  text-decoration: none;
}
.organization-card p:not(.organizations__kicker) {
  max-width: 65ch;
  line-height: 1.65;
  color: var(--text-soft);
  white-space: pre-line;
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  overflow: hidden;
}
.organization-card__link {
  display: inline-flex;
  align-items: center;
  gap: 1rem;
  min-height: 48px;
  padding: 0.8rem 1rem;
  border: 1px solid var(--line-strong);
  border-radius: 0.65rem;
  text-decoration: none;
  font-size: 0.9rem;
}
.organization-card a:hover {
  text-decoration: underline;
}
.organizations__empty {
  padding: 2rem;
  border: 1px dashed var(--line-strong);
  border-radius: 1rem;
}
.organizations__empty h2,
.organizations__empty h3 {
  font-size: 1.3rem;
}
.organizations__pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-top: 2rem;
}
.organizations__pagination span {
  color: var(--text-soft);
  font-size: 0.85rem;
}
@media (max-width: 800px) {
  .organizations__intro {
    grid-template-columns: 1fr;
    gap: 1.5rem;
  }
  .organizations__intro h1 {
    max-width: 17ch;
  }
}
@media (max-width: 550px) {
  .organization-card {
    grid-template-columns: 1fr;
    gap: 0.75rem;
  }
  .organization-card__link {
    justify-content: space-between;
  }
  .organizations__search {
    align-items: stretch;
    flex-direction: column;
  }
  .organizations__search label {
    max-width: none;
  }
  .organizations__intro h1 {
    font-size: clamp(2.3rem, 10vw, 3.5rem);
  }
}
</style>
