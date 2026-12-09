# Resolución del worker del mapa en desarrollo (#108)

La auditoría local encontró un mapa con WebGL y estilo cargados, pero sin puntos ni grupos: `e.endsWith is not a function`. La corrección preserva la carga diferida y el mapa 2D de respaldo. No cambia backend, API, catálogo, CSP, dependencias, teselas ni preferencias del navegador.

## Causa reproducida

Con Vite 8.3.5 y MapLibre GL JS 6.20.0 fijados en este proyecto, la importación **dinámica directa** del módulo profundo `maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url` devuelve en desarrollo una función (la clase interna del worker), aunque `setWorkerUrl` necesita una URL string. La petición responde 200: comprobar sólo HTTP no descubre el error. El mismo código anterior compila correctamente en un build.

Dos controles con procesos y cachés nuevos distinguen el caso: la importación estática de ese módulo devuelve la URL esperada; una importación dinámica de un worker local también funciona. No se atribuye el fallo a toda importación dinámica de Vite ni se identifica sin evidencia un paso interno del optimizador.

## Cambio

`frontend/src/map/workerUrl.ts` importa estáticamente `?worker&url`, comprueba el tipo y resuelve una URL absoluta desde `import.meta.url`. `CulturalMap.vue` importa ese pequeño adaptador de forma diferida, dentro del manejo de errores existente, junto al SDK.

La URL absoluta importa para una ficha HTML servida directamente por Django: el origen del documento puede diferir del origen de sus módulos Vite. Resolver desde el documento provocaba un 404 del worker en el puerto Django. Resolver desde el módulo conserva el origen de los assets. Mantener el adaptador diferido permite montar el mapa 2D si no se puede importar el adaptador o ejecutar el worker, y reintentar después de recuperarse la red.

El worker compilado conserva nombre y contenido respecto al build de control: `maplibre-gl-worker-0LGx899i.js`, 556261 bytes, SHA-256 `770548555f2ef9a6792ce8d14495978fedfba53fcfa4a26fc8538bd286210331`. No se cambian extensiones, MIME ni políticas de seguridad. MapLibre 6.20 utiliza `setWorkerUrl`; no expone `setWorkerClass` en su API pública.

## Prueba que falla antes y pasa después

La fixture monta el `CulturalMap.vue` real con dos puntos FICTICIOS coincidentes, el SDK real, su worker real y una caché Vite nueva. Únicamente las teselas se sustituyen por una imagen transparente; no hay backend, cuentas, datos editoriales ni escrituras. Exige un cluster y abre su selector para comprobar ambos eventos: un canvas o un HTTP 200 por sí solos no hacen pasar la prueba.

- Base `34f3493c890c3eaef1baa3fe3743bea171dbe182`: cero workers, cero clusters y errores `e.endsWith is not a function`; falla.
- Corrección: un worker de módulo, un cluster y los dos eventos en el selector; sin errores JS ni HTTP fallidos; pasa.
- El mismo runner versionado sale con código 1 sobre la base y código 0 con el parche. Resultados compactos en `docs/evidence/map-worker-resolution/`. El runner es `frontend/browser-tests/map-worker.mjs`. Es una comprobación local adicional; no se presenta como prueba ejecutada por CI.

## Cómo repetir la regresión local

Requiere las dependencias fijadas del frontend y Playwright con Chromium en una instalación de QA separada. No modifica `package.json` ni el lockfile, y no forma parte de `pnpm test` o CI. El comando puede ejecutarse desde `frontend/`:

```bash
RADAR_PLAYWRIGHT_MODULE=/ruta/al/toolbox/node_modules/playwright/index.mjs \
RADAR_CHROMIUM_PATH=/ruta/al/chromium \
node browser-tests/map-worker.mjs
```

Si Playwright y su navegador ya están disponibles con su resolución normal, esas variables son opcionales. `RADAR_FRONTEND_ROOT=/ruta/otra-copia/frontend` permite correr el **mismo** runner contra la base anterior, con sus dependencias disponibles. `RADAR_WORKER_EVIDENCE_PATH=/tmp/resultado.json` fija dónde guardar el resultado antes de las aserciones. El runner usa puerto efímero y caché nueva, cierra sus procesos y elimina sólo esa caché al salir. No desactiva la seguridad de origen del navegador.

## Verificación y límites

- Formato, lint, tipos, tres archivos de pruebas Node y build correctos. Persiste el aviso previo de tamaño del chunk MapLibre.
- Chromium 159 y Brave 158 con perfil temporal y ventana real: ficha, mapa y widget funcionan tanto en Vite como compilados. En desarrollo se prueba además HTML de Django con módulos de otro puerto.
- Compilado: 18/18 casos, tres superficies × 1440×900 / 768×1024 / 390×844 × claro/oscuro; WebGL real, worker 200 y pines. Sin errores JS de página ni desbordamiento global. `auth/me` anónimo 403 es esperado.
- Selección, grupos y foco tras Escape conservados en WebGL/2D; cambiar de motor y volver funciona. Bloquear por separado el worker o el adaptador en las tres superficies conserva los pines en 2D; liberar y reintentar vuelve a WebGL.
- Worker compilado con contenido idéntico al control; manifiesto de este candidato `843899ff900b4594d03bc57de7e6a29277340d16594935e78f82f5e8e56fb5c0`.
- Las teselas e imágenes de terceros se bloquearon expresamente en la revisión funcional; sus avisos son esperados. No se certifica disponibilidad de la cartografía externa, todo perfil Brave, lector real o toda la UI.
- El servidor Django aislado del compilado no sirve `/assets`; preview sí sirve esos assets y proxifica el HTML original sin reescritura ni cambios CSP. La ficha compilada se prueba por preview; el 404 de assets al entrar directamente al puerto backend es una limitación del harness. Esta rama usa locale `en-US` en la ficha para aislar el bug de coordenadas #103, corregido en otro PR.

La revisión distingue Vite de desarrollo, build compilado y CI. Se registrarán sus resultados observados sin convertir un resultado local en un despliegue. Brave se prueba con un perfil temporal del mismo usuario, sin leer ni modificar el perfil personal, Shields, GPU o extensiones. Esto no identifica por sí solo la causa del fallo histórico en el perfil del propietario.

No se despliega ni se modifican datos de TEST o producción. No hay migraciones. Las correcciones de coordenadas por idioma, semántica de pines, movimiento e idiomas de la ficha se revisan en PR separados; esta rama parte de main y no las incorpora por inferencia.

Referencias primarias: [importación de workers en Vite](https://vite.dev/guide/features.html#web-workers), [URLs de assets e import.meta.url](https://vite.dev/guide/assets.html) y [MapLibre setWorkerUrl](https://maplibre.org/maplibre-gl-js/docs/API/functions/setWorkerUrl/).
