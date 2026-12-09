import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'

if (typeof workerUrl !== 'string' || !workerUrl)
  throw new Error('No se pudo resolver la URL del worker del mapa.')

export default new URL(workerUrl, import.meta.url).href
