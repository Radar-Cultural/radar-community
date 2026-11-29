<script setup lang="ts">
import { t } from '../i18n'
import { onMounted, onUnmounted, ref } from 'vue'
import { listEvents, RadarApiError, type CulturalEvent } from '../api/radar'
import { randomHighlights } from '../api/discovery'
import HomeHero from './HomeHero.vue'
import AudienceSection from './AudienceSection.vue'
import RouteStory from './RouteStory.vue'
import ValueScenes from './ValueScenes.vue'
import { communityTeam as team } from '../data/community'

const events = ref<CulturalEvent[]>([])
const agendaState = ref<'loading' | 'ready' | 'error'>('loading')
const request = new AbortController()

async function loadEvents() {
  agendaState.value = 'loading'
  try {
    const data = await randomHighlights(request.signal).catch((cause: unknown) => {
      if (!(cause instanceof RadarApiError) || ![404, 405].includes(cause.status)) throw cause
      return listEvents(
        {
          not_finished_at: new Date().toISOString(),
          status: 'EventScheduled',
          ordering: 'starts_at',
          page_size: 8,
        },
        request.signal,
      )
    })
    events.value = data.results
    agendaState.value = 'ready'
  } catch {
    if (!request.signal.aborted) agendaState.value = 'error'
  }
}

onMounted(() => void loadEvents())
onUnmounted(() => request.abort())
</script>

<template>
  <div class="home-page">
    <HomeHero :events="events" :state="agendaState" @retry="loadEvents" />

    <AudienceSection />

    <RouteStory />

    <ValueScenes :events="events" :state="agendaState" @retry="loadEvents" />

    <section id="coafina" class="home-coafina home-section" aria-labelledby="home-coafina-title">
      <div class="page-width">
        <div class="home-section-head">
          <div>
            <p>{{ t('CoAfina 2026 · Reto 09') }}</p>
            <h2 id="home-coafina-title">{{ t('Una agenda') }} <br />{{ t('muchas manos') }}</h2>
          </div>
          <p>
            {{
              t(
                'El reto explora cómo publicar y compartir datos culturales entre agendas independientes. Colaboradores pueden trabajar en publicación, intercambio de datos y experiencias de descubrimiento.',
              )
            }}
          </p>
        </div>
        <div class="home-coafina__grid">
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
            <p class="home-coafina__note">
              {{
                t(
                  'Roles documentados en la coordinación; la asesoría de mercadotecnia figura como provisional.',
                )
              }}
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
