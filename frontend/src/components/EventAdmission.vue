<script setup lang="ts">
import { t, language } from '../i18n'
import type { CulturalEvent } from '../api/radar'
defineProps<{ event: Pick<CulturalEvent, 'admission_type' | 'admission_options'> }>()
const availability = {
  InStock: 'Disponible',
  SoldOut: 'Agotado',
  PreOrder: 'Reserva anticipada',
  LimitedAvailability: 'Disponibilidad limitada',
  OnlineOnly: 'Sólo en línea',
  OfflineOnly: 'Sólo presencial',
}
function price(value: string | number, currency: string) {
  try {
    return new Intl.NumberFormat(language.value, {
      style: 'currency',
      currency,
      currencyDisplay: 'code',
    }).format(Number(value))
  } catch {
    return `${value} ${currency}`
  }
}
</script>
<template>
  <ul v-if="event.admission_options.length" class="event-admission" role="list">
    <li v-for="(option, index) in event.admission_options" :key="`${option.name}-${index}`">
      <strong>{{ option.name }}</strong
      ><span>{{ price(option.price, option.price_currency) }}</span
      ><span v-if="option.availability">{{ t(availability[option.availability]) }}</span
      ><a v-if="option.url" :href="option.url" target="_blank" rel="noopener noreferrer">{{
        t('Consultar entrada ↗')
      }}</a>
    </li>
  </ul>
  <p v-else>
    {{
      t(
        event.admission_type === 'free'
          ? 'Entrada libre'
          : 'Consulta las opciones de entrada en la fuente de esta función.',
      )
    }}
  </p>
</template>
<style scoped>
.event-admission {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 1rem;
}
.event-admission li {
  display: grid;
  gap: 0.35rem;
  line-height: 1.6;
  font-size: 0.9rem;
}
.event-admission span {
  color: var(--text-soft);
}
.event-admission a {
  color: var(--accent-ink);
  font-size: 0.85rem;
}
.event-admission strong {
  overflow-wrap: anywhere;
}
</style>
