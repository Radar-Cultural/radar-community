<script setup lang="ts">
import { t } from '../i18n'
import { onMounted, onUnmounted, ref } from 'vue'
import AudienceSymbol from './AudienceSymbol.vue'

const root = ref<HTMLElement | null>(null)
const visible = ref(false)
let observer: IntersectionObserver | undefined
const audiences = [
  {
    name: 'Personas curiosas',
    kind: 'curious',
    href: '/agenda/',
    detail: 'Descubre un plan y mira tu ciudad de otra manera',
  },
  {
    name: 'Artistas y creadores',
    kind: 'artist',
    href: '/publicar/',
    detail: 'Acerca tu trabajo a nuevos públicos',
  },
  {
    name: 'Espacios culturales',
    kind: 'space',
    href: '/publicar/',
    detail: 'Da visibilidad a lo que sucede en tu espacio',
  },
  {
    name: 'Colectivos',
    kind: 'collective',
    href: '/publicar/',
    detail: 'Comparte los encuentros que construyen comunidad',
  },
  {
    name: 'Difusores',
    kind: 'publisher',
    href: '/cuenta/',
    detail: 'Ayuda a que un evento encuentre a su público',
  },
  {
    name: 'Desarrolladores',
    kind: 'developer',
    href: '/widgets/',
    detail: 'Conecta una agenda con datos culturales abiertos',
  },
] as const
onMounted(() => {
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        visible.value = true
        observer?.disconnect()
      }
    },
    { threshold: 0.15 },
  )
  if (root.value) observer.observe(root.value)
})
onUnmounted(() => observer?.disconnect())
</script>
<template>
  <section
    id="para-quien"
    ref="root"
    class="audiences home-section"
    :class="{ 'audiences--visible': visible }"
    aria-labelledby="audiences-title"
  >
    <div class="page-width">
      <div class="audiences__intro">
        <p class="flow-kicker">{{ t('La cultura se encuentra entre personas') }}</p>
        <h2 id="audiences-title">
          {{ t('Un lugar para quienes') }} <br /><span>{{ t('viven la cultura') }} </span>
        </h2>
        <p>
          {{
            t(
              'Para encontrar un plan, compartir lo que sucede y conectar nuevas miradas. Hay una forma de participar para ti.',
            )
          }}
        </p>
      </div>
      <ul class="audiences__list" role="list">
        <li
          v-for="(audience, index) in audiences"
          :key="audience.name"
          :style="{ '--audience-index': index }"
        >
          <a :href="audience.href"
            ><span class="audiences__shape" aria-hidden="true"
              ><AudienceSymbol :kind="audience.kind" /></span
            ><span
              ><strong>{{ t(audience.name) }}</strong
              ><small>{{ t(audience.detail) }}</small></span
            ><span class="audiences__arrow" aria-hidden="true">↗</span></a
          >
        </li>
      </ul>
      <p class="audiences__note">
        {{
          t(
            'Explorar es libre y no requiere una cuenta. Las aportaciones pasan por revisión antes de publicarse.',
          )
        }}
      </p>
    </div>
  </section>
</template>
<style scoped>
.audiences {
  border-top: 1px solid var(--line);
}
.audiences__intro {
  text-align: center;
  max-width: 48rem;
  margin: 0 auto 3.5rem;
}
.audiences__intro h2 {
  margin: 0;
  font: 600 clamp(2.4rem, 4.6vw, 4.7rem)/1.13 var(--display);
  letter-spacing: -0.045em;
}
.audiences__intro h2 span {
  color: var(--accent-ink);
}
.audiences__intro > p:last-child {
  margin: 1.4rem auto 0;
  max-width: 36rem;
  color: var(--text-soft);
  font-size: 1rem;
  line-height: 1.7;
}
.audiences__list {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1.3rem;
  margin: 0;
  padding: 0 0 2rem;
  list-style: none;
}
.audiences__list li {
  min-width: 0;
}
.audiences__list li:nth-child(3n + 2) {
  transform: translateY(1.25rem);
}
.audiences__list a {
  display: flex;
  align-items: center;
  gap: 1rem;
  min-height: 7.8rem;
  padding: 1.3rem;
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 1.4rem;
  text-decoration: none;
}
.audiences__shape {
  display: block;
  flex: 0 0 3.7rem;
  width: 3.7rem;
  height: 3.7rem;
  transform: rotate(-7deg);
  transition: transform 360ms var(--ease-out);
  pointer-events: none;
}
.audiences__list a:hover .audiences__shape,
.audiences__list a:focus-visible .audiences__shape {
  transform: rotate(7deg) scale(1.05);
}
.audiences__list strong {
  display: block;
  font: 600 1rem/1.4 var(--display);
}
.audiences__list small {
  display: block;
  margin-top: 0.4rem;
  color: var(--text-soft);
  font-size: 0.8rem;
  line-height: 1.5;
}
.audiences__arrow {
  margin-left: auto;
  align-self: start;
  color: var(--accent-ink);
}
.audiences__note {
  text-align: center;
  margin: 2rem auto 0;
  max-width: 42rem;
  color: var(--text-soft);
  font-size: 0.85rem;
  line-height: 1.6;
}
@media (prefers-reduced-motion: no-preference) {
  .audiences--visible .audiences__list a {
    animation: audience-arrive 600ms var(--ease-out) both;
    animation-delay: calc(var(--audience-index) * 65ms);
  }
  @keyframes audience-arrive {
    from {
      opacity: 0.6;
      transform: translateY(1rem);
    }
    to {
      opacity: 1;
      transform: none;
    }
  }
}
@media (max-width: 1000px) {
  .audiences__list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .audiences__list li:nth-child(3n + 2) {
    transform: none;
  }
  .audiences__list li:nth-child(even) {
    transform: translateY(1rem);
  }
}
@media (max-width: 600px) {
  .audiences__intro {
    text-align: start;
    margin-bottom: 2rem;
  }
  .audiences__intro h2 {
    font-size: clamp(2rem, 8.7vw, 3rem);
  }
  .audiences__list {
    grid-template-columns: 1fr;
    gap: 0.75rem;
    padding-bottom: 0;
  }
  .audiences__list li:nth-child(even) {
    transform: none;
  }
  .audiences__list a {
    min-height: 6rem;
    padding: 1rem;
  }
  .audiences__shape {
    flex-basis: 3rem;
    width: 3rem;
    height: 3rem;
  }
  .audiences__list strong {
    font-size: 0.95rem;
  }
}
@media (prefers-reduced-motion: reduce) {
  .audiences__shape {
    transition: none;
  }
}
</style>
