<script setup lang="ts">
import { t } from '../i18n'
import BrandMark from './BrandMark.vue'
import InstallApp from './InstallApp.vue'
import CulturalMorph from './CulturalMorph.vue'
import { backendPortal } from '../api/links'
</script>
<template>
  <footer class="site-footer">
    <div class="page-width site-footer__invitation">
      <div>
        <p>{{ t('Radar Cultural · Descubrir y conectar') }}</p>
        <h2>
          {{ t('Que nadie') }}<br /><span>{{ t('se la pierda') }}</span>
        </h2>
        <a href="/agenda/">{{ t('Explorar la agenda') }}<span aria-hidden="true">↗</span></a>
      </div>
      <CulturalMorph />
    </div>
    <div class="site-footer__inner page-width">
      <div class="site-footer__brand">
        <BrandMark />
        <p>
          {{
            t('Eventos, experiencias y espacios culturales. Difusión gratuita y datos abiertos.')
          }}
        </p>
      </div>
      <nav :aria-label="t('Explorar')">
        <strong>{{ t('Explora') }}</strong
        ><a href="/agenda/">{{ t('Agenda') }}</a
        ><a href="/mapa/">{{ t('Mapa') }}</a
        ><a href="/publicar/">{{ t('Compartir un evento') }}</a
        ><a href="/widgets/">{{ t('Widgets') }}</a>
      </nav>
      <nav :aria-label="t('Proyecto')">
        <strong>{{ t('Conecta') }}</strong
        ><a href="/colaborar/">{{ t('Colaborar') }}</a
        ><a href="/colaborar/#coafina-2026">{{ t('CoAfina 2026') }}</a
        ><a :href="backendPortal">{{ t('API y documentación') }}</a
        ><a href="https://github.com/Radar-Cultural/radar-community">{{ t('Repositorio ↗') }}</a
        ><a href="/cuenta/">{{ t('Mi cuenta') }}</a>
      </nav>
      <nav :aria-label="t('Información')">
        <strong>{{ t('Información') }}</strong
        ><a href="/privacidad/">{{ t('Privacidad') }}</a
        ><a href="/terminos/">{{ t('Términos') }}</a
        ><a href="/codigo-de-conducta/">{{ t('Código de conducta') }}</a>
      </nav>
    </div>
    <div class="site-footer__bottom page-width">
      <InstallApp /><a href="#contenido">{{ t('Volver arriba ↑') }}</a>
    </div>
  </footer>
</template>
<style scoped>
.site-footer {
  background: var(--dark-canvas);
  color: var(--light-text);
  --text: #f7f5f0;
  --text-soft: #cbc5ce;
  --accent-ink: #ffb5ae;
  --focus-ring: #ffb5ae;
  overflow: clip;
}
.site-footer__invitation {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 3rem;
  padding-block: clamp(3rem, 6vw, 6rem);
  border-bottom: 1px solid rgb(247 245 240/0.2);
}
.site-footer__invitation p {
  font-size: 0.8rem;
  color: var(--text-soft);
  margin: 0 0 1.5rem;
}
.site-footer h2 {
  font: 600 clamp(2.8rem, 6.6vw, 7rem)/1.1 var(--display);
  letter-spacing: -0.055em;
  margin: 0 0 2rem;
}
.site-footer h2 span {
  color: #ffb5ae;
}
.site-footer__invitation a {
  display: inline-flex;
  align-items: center;
  justify-content: space-between;
  gap: 2rem;
  min-height: 48px;
  padding: 0.85rem 1.3rem;
  border: 1px solid #cbc5ce;
  border-radius: 3rem;
  text-decoration: none;
  font-size: 0.9rem;
}
.site-footer__invitation a:hover {
  background: var(--dark-surface);
}
.site-footer__inner {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) repeat(3, minmax(0, 0.7fr));
  gap: clamp(2rem, 5vw, 6rem);
  padding-block: 4rem;
}
.site-footer__brand p {
  max-width: 22rem;
  margin: 1.5rem 0 0;
  color: var(--text-soft);
  font-size: 0.9rem;
  line-height: 1.7;
}
.site-footer nav {
  display: flex;
  flex-direction: column;
  align-items: start;
  gap: 0.25rem;
  min-width: 0;
}
.site-footer nav strong {
  margin-bottom: 0.8rem;
  color: #ffb5ae;
  font-size: 0.8rem;
}
.site-footer nav a {
  color: #cbc5ce;
  font-size: 0.88rem;
  line-height: 1.5;
  padding: 0.55rem 0;
  text-decoration: none;
  overflow-wrap: anywhere;
}
.site-footer nav a:hover {
  color: #f7f5f0;
  text-decoration: underline;
  text-underline-offset: 0.3rem;
}
.site-footer__bottom {
  display: flex;
  align-items: start;
  justify-content: space-between;
  gap: 2rem;
  padding-block: 1.5rem 2rem;
  border-top: 1px solid rgb(247 245 240/0.2);
  color: #cbc5ce;
  font-size: 0.85rem;
}
.site-footer__bottom > a {
  padding-block: 0.65rem;
  min-height: 44px;
  white-space: nowrap;
}
@media (max-width: 950px) {
  .site-footer__inner {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .site-footer__brand {
    grid-column: 1/-1;
  }
  .site-footer__invitation .cultural-morph {
    width: 13rem;
  }
}
@media (max-width: 550px) {
  .site-footer__inner {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 2.5rem 1rem;
    padding-block: 3rem;
  }
  .site-footer__invitation {
    gap: 1rem;
    align-items: end;
  }
  .site-footer__invitation .cultural-morph {
    width: 6rem;
    flex: none;
    margin-bottom: 4rem;
  }
  .site-footer__invitation a {
    gap: 0.75rem;
    padding-inline: 1rem;
    font-size: 0.8rem;
  }
  .site-footer h2 {
    font-size: clamp(2.2rem, 9vw, 3rem);
  }
  .site-footer__invitation p {
    max-width: 15rem;
  }
  .site-footer__bottom {
    flex-direction: column;
    gap: 1rem;
  }
  .site-footer__brand :deep(.brand) {
    font-size: 1.7rem;
  }
}
@media (max-width: 360px) {
  .site-footer__invitation .cultural-morph {
    display: none;
  }
}
</style>
