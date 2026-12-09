# Ficha y mapa en cuatro idiomas — #109, parte de #92

La ficha SSR conserva el idioma que entrega Django: etiquetas accesibles de navegación,
cuenta/tema/menú, enums de interfaz y mensajes de hora/carga/error usan gettext o
translate_ui. Las traducciones dentro del script se escapan con escapejs. Los nombres,
descripciones, categorías y recintos de los eventos no se traducen por inferencia.

EventLocationMap localiza sus controles, estados, nota y distancia con los catálogos e Intl.
Los dos entrypoints SSR inicializan una sola promesa y un solo conjunto de listeners
desde html.lang, normalizando es/en/fr/pt. initLanguage sin argumento conserva el inicio
SPA por cookie. La cookie de idioma prevalece sobre Accept-Language en Django; el tema
guardado en localStorage es independiente. La normalización del idioma no se aplica a
coordenadas de máquina: se mantiene unlocalize de PR105.

Si el chunk de idioma falla, la ficha SSR mantiene su idioma y los controles Vue siguen
montados con cadenas fuente españolas y raíces lang=es. No se reescriben HTML, CSP o
componentes durante las pruebas. Esto evita perder el mapa, sin fingir una traducción
cuyo catálogo no se pudo cargar.

## Validación

- Dos pruebas nuevas Django: ES/EN/FR/PT sin cookie, texto original, coordenadas y cadenas
  JS con apóstrofe escapado;16 relacionadas pasan. Suite completa420SQLite,73,619s,
  16omisiones; Ruff/check y migraciones sin deriva correctos.
- La primera ejecución completa usó el env de navegador con escrituras OFF y produjo13
  fallos de equipos/capabilities que esperan defaults de DEBUG. Se repitió con un env
  mínimo exclusivo de tests, equivalente a CI salvo SQLite. No se cambiaron pruebas de
  equipos/permisos ni los flags del navegador o servicios para hacerlas pasar.
- Cuatro pruebas nuevas del módulo real de idioma: promesa/listeners compartidos,
  normalización, cookieFR, fallo de chunk sin cambiar lang/cookie SSR y selección fallida
  seguida de opción válida. El loader JSON es sólo de pruebas, sin dependencias nuevas.
- Formato/lint/tipos, suite frontend de cuatro archivos y build pasan; aviso previo MapLibre.
- Chromium Vite:24combinaciones (4idiomas×390/768/1440×2temas), sin desborde. Inglés sin
  cookie, cookieFR+cabeceraEN, tema oscuro y errores de geolocalización/módulo comprobados.
- Build real: cuatro idiomas sin cookie y un caso de chunk inglés bloqueado usando su
  ruta real del manifiesto. Controles/mapa/mensajes/distancia correctos, un pin2D por caso;
  el fallo conserva ficha y controles con lang español, sin pageerror. Coordenadas con punto decimal.

El cliente compilado usa preview5185 con backend8033 DEBUG/SQLite privado; sólo el resolver
de assets original recibe configuración de manifiesto. No es validación de configuración
de producción o PostgreSQL. Geolocalización es ficticia; terceros bloqueados deliberadamente.
La vista previa de este módulo no incorpora la corrección independiente de marcadores #104.

## Continuidad

Rama apilada sobre PR105; su PR se abre contra main para ejecutar el CI vigente y debe
integrarse después de ese padre. CI se anota en el PR tras observarlo, sin inferirlo desde
los tests locales. Evidencia sanitizada: `evidence/2026-12-09-event-detail-i18n/`.

#92 continúa abierta para otras rutas y mensajes compartidos, errores backend/HTTP y
cobertura integral. No se cambian modelos, API, datos de eventos, imágenes ni créditos.
Sin merge, migración ni despliegue en TEST/producción.
