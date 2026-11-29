<script setup lang="ts">
import { t } from '../i18n'
function reload() {
  window.location.reload()
}
</script>
<template>
  <section class="page-load-error page-width" role="alert">
    <p class="flow-kicker">{{ t('No se pudo abrir esta vista') }}</p>
    <h1>{{ t('Vuelve a cargar la página') }}</h1>
    <p>
      {{
        t(
          'Comprueba tu conexión. Si estabas guardando algo, revisa su estado antes de volver a enviarlo.',
        )
      }}
    </p>
    <button class="flow-button" type="button" @click="reload">{{ t('Volver a cargar') }}</button
    ><a href="/">{{ t('Ir al inicio') }}</a>
  </section>
</template>
<style scoped>
.page-load-error {
  padding-block: 5rem;
  max-width: 50rem;
  min-height: 60svh;
}
.page-load-error h1 {
  font: 600 clamp(2rem, 5vw, 4rem)/1.2 var(--display);
  letter-spacing: -0.04em;
}
.page-load-error > p {
  max-width: 35rem;
  line-height: 1.7;
}
.page-load-error > a {
  display: inline-block;
  margin-inline-start: 1.5rem;
}
</style>
