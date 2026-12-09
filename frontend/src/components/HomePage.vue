<script setup lang="ts">
import { t } from '../i18n'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import type { CulturalEvent } from '../api/radar'
import { homeHighlights } from '../api/discovery'
import HomeHero from './HomeHero.vue'
import AudienceSection from './AudienceSection.vue'
import RouteStory from './RouteStory.vue'
import ValueScenes from './ValueScenes.vue'
import { communityTeam as team } from '../data/community'

const events = ref<CulturalEvent[]>([])
const agendaState = ref<'loading' | 'ready' | 'error'>('loading')
const position = ref<{ lat: number; lon: number }>()
const localCount = ref(0),
  locating = ref(false),
  locationError = ref('')
let request: AbortController | undefined
let locationRun = 0
const selection = computed(() =>
  position.value
    ? t(
        localCount.value
          ? 'Primero, eventos a menos de 50 km'
          : 'Sin eventos cercanos: descubre otras zonas',
      )
    : t(
        localCount.value
          ? 'Primero Puebla, después el mundo'
          : 'Sin eventos vigentes en Puebla: descubre otras zonas',
      ),
)

async function loadEvents() {
  request?.abort()
  const current = new AbortController()
  request = current
  agendaState.value = 'loading'
  try {
    const data = await homeHighlights(current.signal, position.value)
    if (current.signal.aborted) return
    events.value = data.results
    localCount.value = data.local_count ?? 0
    agendaState.value = 'ready'
  } catch {
    if (!current.signal.aborted) agendaState.value = 'error'
  }
}

function useLocation() {
  locationError.value = ''
  if (!navigator.geolocation) {
    locationError.value = 'Tu navegador no ofrece ubicación. Puedes seguir explorando Puebla.'
    return
  }
  const run = ++locationRun
  locating.value = true
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      if (run !== locationRun) return
      locating.value = false
      position.value = {
        lat: Number(coords.latitude.toFixed(2)),
        lon: Number(coords.longitude.toFixed(2)),
      }
      void loadEvents()
    },
    () => {
      if (run !== locationRun) return
      locating.value = false
      locationError.value = 'No pudimos obtener tu ubicación. Conservamos la selección anterior.'
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 },
  )
}

function usePuebla() {
  locationRun++
  locating.value = false
  position.value = undefined
  locationError.value = ''
  void loadEvents()
}

onMounted(() => {
  void loadEvents()
  if (location.hash === '#coafina') {
    requestAnimationFrame(() => {
      if (location.hash === '#coafina') {
        document
          .getElementById('comunidad')
          ?.scrollIntoView({ block: 'start', behavior: 'instant' })
      }
    })
  }
})
onUnmounted(() => {
  request?.abort()
  locationRun++
})
</script>

<template>
  <div class="home-page">
    <HomeHero :events="events" :state="agendaState" :selection="selection" @retry="loadEvents">
      <template #location>
        <div class="page-width home-discovery">
          <div class="home-discovery__actions">
            <button type="button" :disabled="locating" @click="useLocation">
              {{ t(locating ? 'Buscando tu ubicación…' : 'Usar mi ubicación') }}
            </button>
            <button v-if="position || locating" type="button" @click="usePuebla">
              {{ t('Volver a Puebla') }}
            </button>
          </div>
          <p>{{ t('Sólo para esta búsqueda. No se guarda en tu perfil.') }}</p>
          <p v-if="locationError" role="status">{{ t(locationError) }}</p>
        </div>
      </template>
    </HomeHero>

    <AudienceSection />

    <RouteStory />

    <ValueScenes :events="events" :state="agendaState" @retry="loadEvents" />

    <section
      id="comunidad"
      class="home-community home-section"
      aria-labelledby="home-community-title"
    >
      <span id="coafina" class="legacy-section-anchor" aria-hidden="true"></span>
      <div class="page-width">
        <div class="home-section-head">
          <div>
            <p>{{ t('Radar Cultural · Comunidad') }}</p>
            <h2 id="home-community-title">{{ t('Una agenda') }} <br />{{ t('muchas manos') }}</h2>
          </div>
          <p>
            {{
              t(
                'Radar Cultural reúne eventos con fuentes revisadas y los comparte mediante agendas, mapas y formatos abiertos. Puedes aportar información y colaborar en su desarrollo.',
              )
            }}
          </p>
        </div>
        <div class="home-community__grid">
          <div>
            <h3>{{ t('Líneas de trabajo') }}</h3>
            <ol>
              <li>{{ t('Publicar eventos con información verificable.') }}</li>
              <li>{{ t('Probar widgets y formatos abiertos.') }}</li>
              <li>{{ t('Explorar festivales, giras y recorridos culturales.') }}</li>
            </ol>
            <a class="home-text-link" href="/colaborar/"
              >{{ t('Colaborar en el proyecto') }} <span aria-hidden="true">↗</span></a
            >
          </div>
          <div>
            <h3>{{ t('Equipo documentado') }}</h3>
            <ul>
              <li v-for="person in team" :key="person.name">
                <strong>{{ person.name }}</strong
                ><span>{{ t(person.role) }}</span>
              </li>
            </ul>
            <p class="home-community__note">
              {{ t('Roles de coordinación del proyecto; cada colaboración conserva su crédito.') }}
            </p>
          </div>
        </div>
      </div>
    </section>

    <section class="home-close home-section" aria-labelledby="home-close-title">
      <div class="home-close__radar" aria-hidden="true"></div>
      <div class="page-width">
        <h2 id="home-close-title">{{ t('La cultura está sucediendo') }}</h2>
        <a class="home-action home-action--solid" href="/agenda/"
          >{{ t('Encuentra tu próximo evento') }} <span aria-hidden="true">↗</span></a
        >
      </div>
    </section>
  </div>
</template>

<style src="../styles/home.css"></style>
