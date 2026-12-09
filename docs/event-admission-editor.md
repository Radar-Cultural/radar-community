# Edición de entradas sin pérdida de información

El editor anterior tomaba sólo el precio y moneda de la primera opción. Al guardar,
reconstruía una sola «Entrada general» sin URL ni disponibilidad, incluso si sólo se
cambiaba el título. El contrato y el backend admiten hasta veinte opciones y conservan
las existentes en un PATCH que no envía ese campo. La corrección pertenece a la UI.

La edición debe conservar cada nombre, precio decimal, moneda explícita, URL y
disponibilidad Schema.org, además del orden. Las opciones se editan individualmente;
no se agregan precios o monedas. Las claves internas de la UI no forman parte del
payload. Quitar una fila es reversible antes de guardar. Cambiar a gratuito envía
una lista vacía conforme al contrato; volver a pago antes de guardar conserva la lista
local. El servidor sigue siendo quien valida el contenido y autoriza la escritura.

No cambia el catálogo público, las identidades, permisos, moderación, imágenes,
atribuciones, sedes o política de publicación. Sólo pruebas locales con datos ficticios;
sin merge, despliegue o escrituras en TEST/producción.

## Evidencia

La reproducción con Vue y Django reales cambió sólo un título de un DEMO que tenía
dos tarifas distintas: PATCH200 devolvió una sola «Entrada general», sin la segunda,
URL o disponibilidad. No se envió el evento a revisión. Se restauraron selectivamente
las filas y relaciones de prueba, comprobando todas las tablas contra el respaldo.

El runner versionado `frontend/browser-tests/admission-options-editor.mjs` usa
ContributePage y cliente reales con HTTP FICTICIO. El formulario original queda rojo;
el candidato pasa doce casos, incluidos roundtrip de dos tarifas, orden/metadatos,
gratuito↔pago, gratuito previo con fila vacía requerida, seis decimales, quitar/deshacer
con foco, opcionales, veinte opciones, controles durante guardado y error503/reintento.
Seis tamaños/temas y teclado a320px sin desborde o errores JS. Ejecutar desde frontend
con `PLAYWRIGHT_MODULE`, `CHROMIUM_PATH` y `node browser-tests/admission-options-editor.mjs`.
Para comparar el original se admite `ADMISSION_BASELINE_SOURCE=/ruta/ContributePage.vue`.

Cuatro tests nuevos de API real pasan: preservación de20 opciones POST→PATCH→GET→DB,
rechazo de21 sin mutar, gratuito con[] y aislamiento/CSRF. Suite local420SQLite en
75,137s,16omitidas. Ruff y frontend formato/lint/tipos/tres archivos Node/build pasan;
persiste el aviso previo MapLibre. El manifiesto de95 archivos compilados es
`499e0f8d4dbc2bae60d8e6dd439f7c18f0c0dbefb25f2f0a7f862b6d5d09ed29`.

[API simulada en navegador](evidence/2026-12-09-event-admission-editor/browser.json) y
[baseline con Django real](evidence/2026-12-09-event-admission-editor/real-baseline.json).
La pérdida de precisión de horarios descubierta durante la prueba está separada en
#130; esta corrección no afirma resolverla. El recorrido final con Django se registrará
tras probar ambos módulos combinados. No se certifican lectores reales, zoom nativo,
correo operativo, aceptación institucional o programación cultural real.
