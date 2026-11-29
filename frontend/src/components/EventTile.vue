<script setup lang="ts">
import { t, language } from '../i18n'
import EventSaveControl from './EventSaveControl.vue'
import { ref } from 'vue'
import type { DiscoveryEvent } from '../api/discovery'
import { formatEventDate } from '../api/formatDate'
import CulturalShape from './CulturalShape.vue'

defineProps<{ event: DiscoveryEvent; priority?: boolean }>()
const imageFailed = ref(false)
const imageLoaded = ref(false)
</script>

<template>
  <article class="event-tile">
    <a class="event-tile__link" :href="`/eventos/${encodeURIComponent(event.slug)}/`">
      <div class="event-tile__art">
        <img
          v-if="event.image && !imageFailed"
          :src="event.image.url"
          alt=""
          :loading="priority ? 'eager' : 'lazy'"
          :fetchpriority="priority ? 'high' : 'low'"
          decoding="async"
          width="640"
          height="420"
          :class="{ 'event-tile__image--loaded': imageLoaded }"
          @error="imageFailed = true"
          @load="imageLoaded = true"
        />
        <CulturalShape v-if="!imageLoaded" kind="stage" />
        <span v-if="event.title.startsWith('DEMO')" class="event-tile__demo">DEMO</span>
        <span class="event-tile__arrow" aria-hidden="true">↗</span>
      </div>
      <div class="event-tile__body">
        <span class="event-tile__category">{{
          t(event.categories[0]?.name || 'Evento cultural')
        }}</span>
        <h3 :lang="event.language_code || undefined">{{ event.title }}</h3>
        <time :datetime="event.starts_at">{{
          formatEventDate(event.starts_at, event.time_zone, 'long')
        }}</time>
        <p>{{ event.summary }}</p>
        <div class="event-tile__place">
          <span>{{
            event.place
              ? [event.place.name, event.place.locality].filter(Boolean).join(' · ')
              : t('En línea')
          }}</span>
          <span v-if="event.distance_km !== undefined"
            >{{
              new Intl.NumberFormat(language, { maximumFractionDigits: 1 }).format(
                event.distance_km,
              )
            }}
            km en línea recta</span
          >
        </div>
        <span class="event-tile__admission"
          >{{ t(event.admission_type === 'free' ? 'Entrada libre' : 'Con costo')
          }}<template v-if="event.attendance_mode === 'MixedEventAttendanceMode'">
            · Híbrido</template
          ></span
        >
      </div>
    </a>
    <p v-if="event.recommendation_reason" class="event-tile__reason">
      {{ event.recommendation_reason }}
    </p>
    <p v-if="event.image && imageLoaded" class="event-tile__credit">
      {{ t('Imagen:') }} {{ event.image.credit }} ·
      <a :href="event.image.source_url" target="_blank" rel="noopener noreferrer">{{
        event.image.license
      }}</a>
    </p>
    <EventSaveControl :event-id="event.id" />
  </article>
</template>

<style scoped>
.event-tile {
  min-width: 0;
  border: 1px solid var(--line);
  border-radius: 1.6rem;
  background: var(--surface);
  overflow: clip;
}
.event-tile__link {
  display: block;
  color: var(--text);
  text-decoration: none;
}
.event-tile__art {
  position: relative;
  display: grid;
  place-items: center;
  height: clamp(11rem, 18vw, 16rem);
  padding: 1rem;
  border-radius: 1.4rem;
  background: color-mix(in srgb, var(--wine) 7%, var(--canvas));
  margin: 0.5rem;
  overflow: hidden;
}
.event-tile__art img,
.event-tile__art .cultural-shape {
  width: 100%;
  height: 100%;
  object-fit: contain;
  transition: transform 360ms var(--ease-out);
}
.event-tile__art img {
  position: absolute;
  inset: 1rem;
  width: calc(100% - 2rem);
  height: calc(100% - 2rem);
  opacity: 0;
}
.event-tile__art img.event-tile__image--loaded {
  opacity: 1;
}
.event-tile__link:hover .event-tile__art img {
  transform: scale(1.025);
}
.event-tile__demo {
  position: absolute;
  top: 0.8rem;
  left: 0.8rem;
  padding: 0.4rem 0.6rem;
  background: var(--canvas);
  color: var(--text);
  font-size: 0.72rem;
  font-weight: 700;
  border: 1px solid var(--line);
  border-radius: 2rem;
}
.event-tile__arrow {
  position: absolute;
  right: 0.75rem;
  bottom: 0.75rem;
  display: grid;
  place-items: center;
  width: 2.7rem;
  height: 2.7rem;
  border-radius: 50%;
  color: var(--ink);
  background: var(--coral);
  font-size: 1.35rem;
}
.event-tile__body {
  padding: 1.2rem 1.5rem 1.5rem;
}
.event-tile__category {
  color: var(--accent-ink);
  font-size: 0.78rem;
  font-weight: 700;
}
.event-tile h3 {
  margin: 0.6rem 0 0.8rem;
  font: 600 clamp(1.2rem, 1.8vw, 1.6rem)/1.25 var(--display);
  letter-spacing: -0.035em;
  overflow-wrap: anywhere;
}
.event-tile time {
  color: var(--text);
  font-size: 0.86rem;
  line-height: 1.5;
}
.event-tile__body > p {
  color: var(--text-soft);
  font-size: 0.95rem;
  line-height: 1.6;
}
.event-tile__place {
  display: grid;
  gap: 0.4rem;
  padding-top: 1rem;
  border-top: 1px solid var(--line);
  font-size: 0.85rem;
  line-height: 1.5;
  color: var(--text-soft);
}
.event-tile__admission {
  display: inline-block;
  margin-top: 0.8rem;
  color: var(--accent-ink);
  font-size: 0.8rem;
  font-weight: 700;
}
.event-tile__reason,
.event-tile__credit {
  margin: 0;
  padding: 0.7rem 1.5rem;
  font-size: 0.74rem;
  line-height: 1.5;
  color: var(--text-soft);
  border-top: 1px solid var(--line);
  overflow-wrap: anywhere;
}
.event-tile__credit a {
  text-underline-offset: 0.2em;
}
@media (prefers-reduced-motion: reduce) {
  .event-tile__art img {
    transition: none;
    transform: none !important;
  }
}
</style>
