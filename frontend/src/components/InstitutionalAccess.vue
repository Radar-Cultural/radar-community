<script setup lang="ts">
import { institutionalPortal } from '../api/links'
import { t } from '../i18n'

defineProps<{ verified: boolean }>()
</script>

<template>
  <section
    id="agendas-organizacion"
    class="flow-panel"
    aria-labelledby="institutional-access-title"
  >
    <h2 id="institutional-access-title" tabindex="-1">{{ t('Agendas de organización') }}</h2>
    <p class="flow-note">
      {{
        t(
          'Consulta las agendas habilitadas para tus equipos. El acceso depende de tu membresía y del estado de cada servicio.',
        )
      }}
    </p>
    <div v-if="verified" class="flow-actions">
      <a class="flow-button" :href="institutionalPortal">{{ t('Abrir mis agendas') }}</a>
    </div>
    <template v-else>
      <p class="flow-note">
        {{
          t(
            'Para abrir tus agendas necesitas verificar el correo de esta cuenta. Revisa las opciones de correo y acceso.',
          )
        }}
      </p>
      <a class="flow-button flow-button--quiet" href="#email-security-title">
        {{ t('Revisar correo y acceso') }}
      </a>
    </template>
  </section>
</template>
