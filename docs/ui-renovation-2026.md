# Renovación de experiencia y colaboración

Trabajo solicitado el 29 de noviembre de 2026, en `feature/back-front-update`.
La línea base de esta iteración se guardó en `/tmp/radar-ui-20261129-baseline`.
Los cambios existentes, incluido el backend concurrente, son base válida.

## Criterio de entrega

Cada sección debe probarse en navegador antes de pasar a la siguiente: temas claro y oscuro,
1440 × 900, 768 × 1024 y 390 × 844, teclado, tacto, movimiento reducido, estados y datos reales.
Compilar no equivale a completar la revisión visual. No se publica ni se confirma el trabajo
sin revisión del propietario según `AGENTS.md`. Los futuros commits de diseño deben acreditar
la colaboración de `@Abigail0546`; no se inventará un correo de coautoría.

## Cobertura del objetivo

| Punto | Entrega | Resultado observado |
| --- | --- | --- |
| 1 | Agenda y filtros separados de fecha/distancia, mezcla por gustos o azar | Seis vistas y flujos; sin pila ni órbita |
| 2 | Hero con eventos públicos aleatorios | Carrusel continuo y alternativa estática con movimiento reducido |
| 3 | Audiencias | Seis símbolos distintos y enlaces a flujos existentes |
| 4 | Historia publicación → revisión → mapa → encuentro | Cuatro escenas, scroll sticky, zoom y bordes reversibles; alternativa normal |
| 5 | Mapa general y ficha | MapLibre/Vue, pines, sondeo, punto arrastrable, alternativa sin arrastre y distancia local |
| 6 | Widgets | Lista/tarjetas/mapa, filtros, selección y personalización; gestión inversa conectada a la API de #21 |
| 7 | Colaborar | Cuatro áreas, GitHub real y propuestas nativas moderadas conectadas a #22; canales independientes |
| 8 | Marca, SEO/OG y PWA | Símbolo e iconos originales, metadatos iniciales y PNG dinámico; instalación física pendiente |
| 9 | Portal Django | Documentación de nueve temas, esquema interactivo y comandos; conserva Django Templates |
| 10 | Header y footer | Isla acrílica, menú accesible y piezas SVG que se recomponen; ficha alineada |
| 11 | Textos y tipografía | Títulos sin punto final, marcas interactivas, Poppins/Instrument Sans OFL |
| 12 | Cuenta y panel | Registro, acceso, preferencias, equipo y contribuciones; el usuario confirmó que Brave ya no se cierra |
| Añadido | Conexión y nuevos bloques de valor | Lecturas directas/proxy 200, validación JSON/timeout/errores; ficha real y diagrama agenda/mapa/widget |

## Referencias y licencias

Craftwork MCP devolvió todas las referencias siguientes como `reference-only`, sin licencia de
reutilización. Sólo se estudian patrones; no se incorporan textos, marcas, imágenes ni código.
Los componentes y SVG de la entrega serán propios. El código externo reutilizado requiere
licencia compatible y aviso conservado en `frontend/THIRD_PARTY_NOTICES.md`.

| Referencia                                                                                                                                                                                                                                                     | Principio a estudiar                             | Decisión                                                                |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ | ----------------------------------------------------------------------- |
| [Askpalette](https://craftwork.design/curated/section/askpalette-4654)                                                                                                                                                                                         | Carrusel protagonista con contenido verificable  | Carrusel público de Askpalette inspeccionado en navegador; adaptación propia a eventos.                         |
| [Iso Meet](https://craftwork.design/curated/section/iso-meet-3473)                                                                                                                                                                                             | Filas escalonadas de audiencias                  | Sección «Who» de Iso Meet inspeccionada; filas escalonadas adaptadas con SVG propios.                                |
| [Recorrido de Hieu Dinh](https://craftwork.design/curated/interface/an-iphone-fitness-route-replay-shows-a-walking-workout-trace-b2f0a7)                                                                                                                       | Continuidad espacial y recorrido con profundidad | Vídeo público inspeccionado. Copy prompt exige cuenta; se usa sólo el patrón de cámara y el guion solicitado. |
| [Riley Hennigh](https://craftwork.design/curated/interface/dark-mode-by-riley-hennigh-e0dbab), [Fuma Nama](https://craftwork.design/curated/interface/dark-mode-by-fuma-nama-82b0e1)                                                                           | Cambio de tema y navegación de documentación     | Inspeccionadas en navegador; adaptación original, sin copiar código ni activos.                                            |
| [Emir Ayaz](https://craftwork.design/curated/interface/footer-by-emir-ayaz-17a962), [Christina](https://craftwork.design/curated/interface/rate-this-navbar-8c433b)                                                                                            | Navegación y cierre del portal                   | Inspeccionadas en navegador; adaptación original, sin copiar código ni activos.                                            |
| [Keerthi](https://craftwork.design/curated/interface/this-is-the-coolest-footer-i-ve-seen-in-a-while-a94ba5), [Outchat](https://craftwork.design/curated/section/outchat-2590), [vera.ux](https://craftwork.design/curated/interface/web-footer-design-2ef15f) | Wordmark y formas de marca en el cierre          | Inspeccionadas en navegador; cuatro piezas SVG propias.                   |
| [Navbar Christina](https://craftwork.design/curated/interface/found-this-cool-navbar-16f0ef), [Swami](https://craftwork.design/curated/interface/built-a-gooey-navbar-component-6554b8)                                                                        | Isla flotante y continuidad de selección         | Inspeccionadas en navegador; controles semánticos Vue propios.        |

La búsqueda y los detalles de Awwwards revisaron FŪDO, Benno’s Light, PodPolite y Everest;
sus contenidos son referencias sin derechos de reproducción. FŪDO aporta el principio de
narrativa ligada al lugar; PodPolite, procedencia junto al contenido. No se copiarán sus assets.

## Bloqueos observados

- Browser Use rechazó inicialmente abrir Askpalette citando una prohibición anterior; el usuario
  confirmó expresamente la nueva autorización. Askpalette y el producto local se abrieron después.
- El control de viewport de IAB no cambia el tamaño real: tras solicitar 1440 × 900 y 390 × 844,
  `innerWidth/innerHeight` siguen en 1280 × 720. El usuario autorizó Playwright/Chromium local; los seis tamaños/temas se verifican con ese navegador.
- El sandbox bloqueó Vite con `listen EPERM`; se autorizó ejecutar el servidor local fuera del
  sandbox. Puerto 5173 ocupado; la sesión propia usa `http://127.0.0.1:5174/`.

Este documento es un seguimiento de trabajo, no una declaración de cumplimiento.

## Evidencia parcial de agenda

- API de descubrimiento visible desde el navegador local; resultados públicos DEMO existentes,
  explicaciones de la mezcla y paginación por cursor del servidor. No se añadieron registros.
- 15 tests de `apps.api.test_nearby_filters` y `apps.api.test_discovery` pasan en SQLite de prueba.
- La carga de imágenes DEMO que apuntan a otra IP local falla en este navegador: la tarjeta ahora
  usa una geometría propia cuando el servidor de imagen no responde, sin sustituir la URL del dato.

## Entorno de verificación aislado

La sesión propia de Vite usa 5174 y apunta al backend local 8002. Se creó una base SQLite
nueva en `/tmp/radar-ui-tools/review.sqlite3`, con migraciones y tres eventos de
`seed_demo_events`, siempre rotulados DEMO. El registro de prueba sólo existe en esa base.
No se modificaron datos de la base del usuario ni sus servidores en 5173/8000.
Playwright es una herramienta temporal en `/tmp`, no una dependencia del proyecto.
El usuario autorizó añadir `maplibre-gl` para adaptar mapcn a Vue. Se instaló 6.20.0 (BSD-3-Clause) usando el almacén pnpm existente `/tmp/radar-pnpm-store`; se conservan los avisos de MapLibre y mapcn. El worker se empaqueta localmente con Vite, sin ejecutar código desde CDN.

La escritura de nombre de usuario no produjo cierre de Chromium durante la prueba inicial.
La investigación de #20 continúa; no se afirma haber encontrado o corregido su causa.

## Evidencia de mapas

- Dependencia directa nueva: `maplibre-gl@6.20.0`; dependencias transitivas de su paquete según lockfile.
  No se añadieron React, Tailwind, iconos ni una biblioteca de animación.
- MapLibre se carga en una división propia (305.59 kB gzip en el build observado); el worker se
  empaqueta como asset local (556.26 kB sin comprimir). Vite avisa del tamaño; el mapa no forma
  parte del JavaScript inicial de la portada.
- Nueve pines de la primera página pública y un resultado cerca de Ciudad de México con una
  ubicación simulada; todas las actividades de prueba conservan el rótulo DEMO. No se añadieron
  datos al backend 8000. La ubicación real del usuario no se solicitó en las pruebas.
- Las fichas Django conservan HTML y 404 reales. Cargan una aplicación Vue pequeña por botón,
  con assets del manifest Vite en producción. Se verificó la ruta real de un evento público,
  ambos temas, distancia local de prueba de 107.3 km y sincronización del tema sin recarga.
- Se corrigieron dos fallos detectados durante pruebas: conversión numérica implícita de Vue en
  el formulario de coordenadas y orden de capas al arrastrar el centro sobre un pin de evento.
- Cinco tests de resolución de assets pasan; 22 tests de eventos y assets pasaron antes de
  incorporar el caso adicional del Host del proxy. No hay cambios de modelo ni migraciones.
- Las teselas OSM exigen atribución y cumplen su propia política de uso; no se promete un
  servicio de mapas ilimitado o sin condiciones. Las etiquetas raster del proveedor no se
  certifican individualmente para AA; la lista y los controles usan texto HTML del sistema.

## Avance de widgets

- Issue creada y verificada: [#21, integración bidireccional de sitios](https://github.com/Radar-Cultural/radar-community/issues/21),
  con etiquetas existentes de backend, API, funcionalidad, prioridad alta y revisión inicial.
  El conector rechazó crear con HTTP 403; `gh` completó la acción autorizada y la lectura posterior
  del conector confirmó la issue. No se crearon claves, conexiones ni escrituras públicas.
- Se añadió al contrato y a la lectura pública el filtro `event_ids`, acotado a doce UUID distintos.
  Se aplica dentro del queryset público y conserva paginación. La selección no revela contenido
  privado ni retirado. Diez tests de widgets, incluyendo dos casos nuevos de selección, pasan.
- Widget Vue renovado en lista/cuadrícula/mapa, con paleta clara/oscura, procedencia, imágenes
  opcionales, densidad, bordes, filtros acotados y máximo doce eventos. MapLibre reemplaza Leaflet
  en el widget. Se verificaron seis casos de tamaño/tema, sin desborde ni errores JS.
- La revisión detectó y corrigió marca repetida, altura del mapa que ocultaba la atribución y
  encuadre que dejaba pines bajo los controles. El generador y el panel privado siguen pendientes.

El generador Vue pasó las seis revisiones visuales y la medición de desborde, también dentro
de iframes de 317–388 px. Se corrigió la prioridad CSS de las formas para que no cubrieran
el titular ni ensancharan el panel. La vista previa y el código generado usan la misma URL.
No hay organizaciones verificadas en el catálogo local consultado: se verificó ese estado
vacío, pero no una selección positiva de organización en navegador.

Las pruebas funcionales del widget (`widget-flows.json`) confirmaron selección de un evento
mediante la API pública, código copiado, personalización, ausencia de coordenadas, vacío,
error/reintento y rechazo de configuración inválida. El acceso anónimo a publicaciones propias
se deriva a iniciar sesión. `private-widget-review.json` verifica el panel «En diseño» en los
seis casos con una cuenta ficticia de la base temporal; sin errores JS ni desborde.

Las pruebas repetidas alcanzaron el límite anónimo real de 120 consultas/hora del backend
8000 (HTTP 429). No se desactivó ni modificó ese límite. Los recorridos restantes se ejecutan
contra el proceso local 8002 y SQLite temporal. Se conservó el estado de error y reintento.

La cuenta ficticia activó su perfil difusor mediante la UI. `GET /me/events/` devolvió 200
y cero publicaciones; el generador impidió aplicar una selección propia vacía, evitando
mostrar por error todo el catálogo. Evidencia: `widget-own-flow.json`. No se crearon eventos
ni organizaciones para esa prueba. Falta una prueba positiva de publicaciones propias con
registros aprobados reales de la persona; la visibilidad pública está cubierta por los tests.

## Colaborar: revisión completada

- `/colaborar/`: CoAfina 2026, Sugerencias, Propuestas y Repo Abierto; consulta pública real de GitHub (4 respuestas 200), tareas paginadas y etiquetas, releases y última ejecución, con fechas de consulta, pausa y reintento.
- Formularios con revisión previa, foco y URL de la plantilla oficial; el envío final requiere confirmación y cuenta en GitHub. Radar no almacena propuestas. Recepción nativa especificada en [#22](https://github.com/Radar-Cultural/radar-community/issues/22); integración bidireccional en [#21](https://github.com/Radar-Cultural/radar-community/issues/21).
- Marca de GitHub: un SVG oficial de Octicons, MIT, con aviso completo. Sin biblioteca de iconos instalada.
- Chromium local: seis combinaciones de viewport/tema, sin desborde ni errores JS (`collaborate-review.json`); inspección de las cinco áreas. `collaborate-flows.json`: revisión/edición con foco, enlace preparado, borrador largo y copia manual, filtro vacío. Ninguna tarea de prueba publicada.

## Marca, SEO e instalación

- Símbolo original compacto, favicon SVG adaptativo y PNG 32/180/192/512, con icono maskable dentro de su zona segura. Sin fuentes nuevas.
- Metadatos iniciales del build para once secciones, canonical sin filtros privados y OG/Twitter de imagen grande. Cuenta y embed no indexables; textos legales conservan provisionalidad. PNG dinámico de sección y evento en Django, 1200×630; sólo eventos públicos, `no-store` y 404 al retirar. Pillow 13.0.0 autorizado, licencia completa en `backend/THIRD_PARTY_NOTICES.md`. Cuatro pruebas específicas pasan.
- PWA con manifiesto, accesos a agenda/mapa y aviso sin conexión. No guarda API, páginas privadas, eventos ni teselas. Chromium confirmó control del service worker, caché de sólo dos recursos, aviso e icono offline; no devolvió evento de instalación en headless, instalación real iOS/Android pendiente.
- `brand-review.json`: seis casos sin desborde ni errores JS; seis capturas de instrucciones, PNG claro/oscuro inspeccionados. `seo-build.json`: once HTML iniciales con metadatos y URL de imagen; `pwa-review.json`: comportamiento offline. No prueba despliegue ni caché de redes sociales.

## Portal de datos

Django Templates conserva portal, esquema, generador y API navegable. Nueva documentación de nueve temas con navegación, comando copiables y una lectura JSON explícita; 200 y dos resultados observados en la BD aislada. El esquema conserva catálogo/identidad sin datos privados; partículas por transform, selección de modelo, lista y movimiento reducido. Paleta y superficies coherentes, enlace de regreso al frontend y enlace desde su pie al portal. `portal-review.json`: 36 combinaciones (seis vistas × seis tamaños/temas) sin desborde de página ni errores JS. El diagrama tiene desplazamiento propio y lista alternativa. Siete pruebas portal/OG pasan.

El objetivo ampliado se leyó en `/home/sergio/.codex/attachments/22600f39-3208-42e1-a607-babf50f3b3a4/goal-objective.md`: añade diagnóstico de conexión y nueva revisión de audiencias, valores, relato sticky con scroll y carrusel continuo. La petición explícita de sticky sustituye para este relato la antigua regla de no fijar secciones; se conserva versión normal con movimiento reducido. AGENTS no se edita.

## Ampliación de portada y navegación

- Barra flotante acrílica, rutas activas, menú con Escape/salida de foco/clic exterior, icono de cuenta con nombre accesible. Pie editorial y cuatro piezas SVG originales que se recomponen, detenidas fuera de vista y con movimiento reducido. `chrome-review.json`: seis casos sin desborde ni errores JS, menú cerrado con Escape; dos fases adicionales del pie inspeccionadas.
- Hero: lectura aleatoria pública con credenciales omitidas; fallback al catálogo existente sólo ante 404/405. Desplazamiento continuo por transform a 27 px/s sin controles visibles, con pausa por foco de teclado, pestaña oculta y fuera de vista; sin clones ni desplazamiento con movimiento reducido. Los duplicados visuales no entran al orden Tab. `hero-continuous.json`: movimiento continuo observado, foco visible, reduced-motion y recuperación tras HTML inválido. Seis vistas inspeccionadas.
- Audiencias: seis símbolos propios distintos (brújula, creación, recinto, colectivo, difusión, código). Seis vistas revisadas en `audience-symbols-*`.
- Se sustituyeron los bloques antiguos por una ficha real consultable (horario/lugar/fuente) y un diagrama interactivo de agenda/mapa/widget. `value-review.json`: seis casos sin desborde, datos y enlaces reales.
- Relato: cuatro escenas separadas (formulario, revisión editorial, mapa y visita), scroll nativo sticky sin interceptar rueda, zoom de fondo y cámara, bordes que desaparecen en inmersión y reaparecen al salir. Salida directa y pasos por teclado; a menos de 650 px de alto o con movimiento reducido vuelve al flujo normal y muestra las cuatro explicaciones. `story-scroll-review.json`: 24 vistas, sticky a 112 px escritorio/tablet y 96 px móvil, cero desborde/error; lista estática de cuatro pasos verificada.
- Se retiró GSAP: no quedaban consumidores salvo inicialización y refresh globales sin animaciones. Esto reduce carga inicial y evita incorporar su licencia específica a nuevas animaciones; las nuevas escenas usan APIs nativas. Se retiraron puntos finales de los cinco encabezados detectados. Poppins e Instrument Sans conservan OFL.
- Conexión: diez lecturas reales (estado/catálogo, directo y proxy en localhost/127.0.0.1) devolvieron 200. Cliente central ahora valida JSON, limita espera a 15 s, conserva cancelación y explica 429; no reintenta escrituras automáticamente. Esto no demuestra la causa de cada fallo visto previamente.

## Cuenta, contribución y confirmación del usuario

El usuario confirmó «Ya no ocurre» al preguntar si Brave seguía cerrándose al escribir el nombre.
En Chromium se escribieron 126 caracteres Unicode, incluso con localStorage bloqueado, sin
peticiones mientras se escribe, errores JavaScript ni cierre. Se protege el acceso al almacenamiento,
la carga asíncrona de vistas y los errores del cliente; no se atribuye una causa original no reproducida.

`auth-functional.json` confirma registro 201, logout 204, login 200 e invitación inválida 400,
siempre con CSRF. Sólo se usaron cuentas ficticias en SQLite aislado. No se copió ninguna identidad.
`account-review.json` cubre acceso, registro, perfil y estado vacío de equipos en seis casos.
El panel consume membresías, invitaciones y permisos existentes; no crea organizaciones por inferencia.
No se pudo probar en navegador la administración positiva de una organización verificada, porque
no hay una en la base aislada. Los tests existentes cubren permisos e invitaciones.

`contribute-review.json` verifica editor global, previsualización Europe/Paris, guardar un borrador
DEMO existente, cancelar su descarte y enviarlo a revisión. No se creó un evento ni se publicó el
borrador. Se restauraron los tres registros con el seed local autorizado. La pertenencia de equipo,
idioma, accesibilidad y relación con quien organiza usan campos que ya estaban en el contrato.
La selección de agrupación explica que corresponde a la página actual; no promete un catálogo completo.

## Comprobaciones antes de la ampliación coordinada

| Comando | Resultado |
| --- | --- |
| pnpm install --frozen-lockfile --store-dir /tmp/radar-pnpm-store | Correcto, lockfile respetado |
| pnpm format:check | Correcto |
| pnpm lint | Correcto, cero warnings |
| pnpm typecheck | Correcto |
| pnpm build | Correcto; aviso de tamaño de MapLibre, cargado bajo demanda |
| pip install --requirement requirements-dev.txt | Correcto en .venv existente; Pillow autorizado |
| ruff format --check . / ruff check . | Correctos |
| manage.py check | Sin problemas |
| manage.py makemigrations --check --dry-run | Sin cambios de modelo |
| manage.py test | 167 pruebas, correctas; 3 omitidas que requieren PostgreSQL |

pnpm no está en PATH: se usó
`/home/sergio/.npm/_npx/1001bfa529cba458/node_modules/.bin/pnpm` (11.28.2).
Backend: `.venv/bin/python`, con `DJANGO_ENV_FILE=/tmp/radar-ui-tools/review.env` y DEBUG local.
La primera suite detectó una expectativa de título con punto final en el test de widget; se actualizó
al nuevo encabezado y la suite completa posterior pasó. ESLint delega los saltos de línea HTML a
Prettier para resolver una colisión de formato; las reglas funcionales no se desactivaron.

La revisión final de ocho vistas incluye 1440×900, 768×1024, 390×844 y 320×900 en ambos temas,
sin desborde de página ni errores JavaScript (`final-review-visible.json`). La ficha muestra imágenes
completas. El mapa del detalle se volvió a comprobar con un evento DEMO público que ya tenía
coordenadas en el servidor 8000, únicamente mediante lectura; seis casos sin errores ni desborde.
El menú de la ficha cierra con Escape y devuelve foco al botón.

## Dependencias y derechos de uso

- Nueva dependencia frontend autorizada: MapLibre GL JS 6.20.0, BSD-3-Clause. Se retiraron Leaflet,
  sus tipos y GSAP sin consumidores. No se añadieron React, Tailwind ni biblioteca de iconos/animación.
- Backend: Pillow 13.0.0 autorizado, licencia completa conservada; permite uso comercial sujeto a
  sus avisos. No se añadieron fuentes ni servicios de generación externos.
- mapcn: patrones adaptados a Vue bajo MIT, aviso conservado. Octicons: un SVG oficial de GitHub,
  MIT, aviso conservado. El componente heredado EventCardStack queda sin consumidores ni bundle;
  conserva su aviso MIT de Componentry. No hay EventOrbit en la portada.
- Craftwork y Awwwards se estudiaron como referencias: no conceden aquí derechos de reproducción.
  No se descargaron kits ni se copiaron imágenes, textos o código de esas referencias.
- Poppins e Instrument Sans conservan OFL. Los SVG nuevos de marca, audiencias, historia y cierre
  son propios. Las imágenes del catálogo mantienen sus condiciones/atribución por registro.
- OpenStreetMap exige atribución y respeto de su política de teselas; no se almacena offline.
- La procedencia/licencia de fotografías heredadas no está verificada con un inventario de fuentes.
  La portada no importa fotografías editoriales directamente; siguen presentes en datos DEMO.
- El repositorio mantiene licencia provisional (#4). Sin decisión del propietario no puede afirmarse
  que todo el proyecto sea reutilizable «como se quiera». No se sustituyó LICENSE.

Fuentes de avisos: [MapLibre](https://github.com/maplibre/maplibre-gl-js/blob/main/LICENSE.txt),
[mapcn](https://github.com/AnmolSaini16/mapcn/blob/main/LICENSE),
[Octicons](https://github.com/primer/octicons/blob/main/LICENSE),
[Pillow](https://github.com/python-pillow/Pillow/blob/13.0.0/LICENSE),
[OSM](https://www.openstreetmap.org/copyright) y
[política de teselas](https://operations.osmfoundation.org/policies/tiles/).

## Revisión manual pendiente

| Dónde | Qué comprobar |
| --- | --- |
| 1440×900, 768×1024, 390×844, claro y oscuro | Leer títulos y tarjetas completos, sin desborde; menú, cuenta, pie e imágenes |
| Inicio, movimiento normal | Carrusel continuo; foco pausa y muestra su enlace; fases distintas de compartir/revisar; sticky, zoom, pérdida y regreso de bordes; salto de historia |
| Inicio, movimiento reducido | Carrusel sin autoplay; cuatro explicaciones en flujo normal; piezas del pie estáticas |
| Agenda | Azar/gustos con sesión; búsqueda; fecha independiente de distancia; localización denegada, vacío, error y reintento; paginación y detalle |
| Mapas | Permiso de ubicación real, arrastre y alternativa por coordenadas/centro; pins, modal, Escape y foco; atribución; distancia en línea recta |
| Widgets | Aplicar filtros, selección propia con publicaciones aprobadas, personalización, código y preview coincidentes; iframe en un sitio real y fullscreen |
| Colaborar | Tareas/etiquetas reales, pausa/actualización, filtro vacío; preparar/revisar/editar propuesta y confirmar en GitHub sólo si se desea enviarla |
| Cuenta y equipo | Revisar en Brave; invitación válida y cambios de permiso con una organización autorizada; cancelación y confirmación de acciones |
| Publicar | Una prueba autorizada de creación completa y revisión editorial; validación global, link obligatorio online y zonas horarias distintas |
| Accesibilidad | Tab, Shift+Tab, foco visible y skip link; lector real (NVDA/VoiceOver); zoom 200 %, textos largos y teclado móvil |
| PWA / redes sociales | Instalar en iOS/Android reales; revisar icono y safe area; validar las imágenes OG en dominio de producción después del despliegue autorizado |

No se ejecutaron Safari, Firefox, lector de pantalla real, instalación física, CI de GitHub ni pruebas
PostgreSQL. El mapa raster no permite certificar cada etiqueta AA; la lista HTML conserva alternativa.
El carrusel sin pausa visible cumple la dirección solicitada pero deja pendiente WCAG 2.2.2; no se
presenta esta entrega como certificación AA integral. El render OG usa las fuentes latinas existentes:
la cobertura de alfabetos no latinos requiere una solución de fuentes antes de garantizar esos PNG.

## Propuesta exacta para AGENTS.md (sin aplicarla)

Sustituir las líneas de dirección, movimiento y paleta por:

> - Dirección vigente: cartografía cultural viva con composición editorial, invitación tipográfica,
>   carrusel de eventos públicos, símbolos propios de audiencias y demostraciones de horario,
>   lugar y fuente. El relato distingue compartir, revisar, encontrar y conectar; la agenda usa
>   tarjetas legibles con filtros explícitos y procedencia.
> - El movimiento acompaña la lectura. La historia de la portada admite scroll sticky solicitado
>   por producto, sin interceptar rueda ni tacto, con enlace para saltarla. Con movimiento reducido
>   o poca altura se muestra en flujo normal y conserva las cuatro explicaciones completas.
> - La interfaz vigente usa fondo claro #faf8f5, tarjetas #ffffff y tinta #121116; fondo oscuro
>   #0b0a0f, tarjetas #16141d y texto #f7f5f0. Acentos coral #ff5a4f, ámbar #ea580c y vino #6b1536.
>   Texto pequeño de acento: vino en claro y #ffb5ae en oscuro. Sobre coral se usa tinta oscura.
>   Poppins Semibold/Bold guía marca y títulos; Instrument Sans guía lectura y controles.

## Estado externo y siguiente revisión

GitHub: repositorio público observado, issues #21 y #22 creadas y verificadas; datos de colaboración
consultados realmente. No se creó una PR ni se cerró #20 automáticamente. El cierre de Brave ya
no ocurre según el propietario; falta su revisión del conjunto antes de confirmar cambios.
Servidor: sólo procesos locales de revisión y SQLite temporal. Cloudflare, Nginx, systemd,
DNS y producción no se modificaron. Sin commit, push, cambio de rama ni despliegue.
Al autorizar commits de diseño se debe acreditar a @Abigail0546, sin inventar identidad de correo.

## Archivos de esta iteración frente a la línea base

La base tenía 157 entradas en `git status`, 79 archivos con diff rastreado y 3605 inserciones /
3893 eliminaciones. El manifiesto SHA-256 conserva 92 archivos de interfaz y plantillas. No era
una copia completa de todos los archivos Python; por ello no se atribuyen automáticamente a esta
iteración los cambios concurrentes. No desapareció ningún archivo del manifiesto base.

| Área | Archivos editados o creados por esta iteración |
| --- | --- |
| Portada | HomePage.vue, HomeHero.vue, AudienceSection.vue, AudienceSymbol.vue, RouteStory.vue, ValueScenes.vue, EventTile.vue |
| Agenda/mapas | AgendaPage.vue, MapPage.vue, CulturalMap.vue, EventLocationMap.vue, EventPage.vue, detailMap.ts; agenda.css, map-page.css, map.css |
| Widgets | WidgetStudio.vue, EmbedWidget.vue, SiteConnectionPanel.vue, api/widgetConfig.ts, styles/widgets.css |
| Colaboración | CollaboratePage.vue, CommunityComposer.vue, GithubMark.vue, api/github.ts, composables/useGithub.ts, data/community.ts, styles/collaborate.css, colaborar/index.html |
| Cuenta/contribución | AccountPage.vue, ContributePage.vue, PreferencePanel.vue, TeamPanel.vue, ConfirmAction.vue, api/teams.ts |
| Marco Vue | App.vue, PageLoadError.vue, PageLoading.vue, SiteHeader.vue, SiteFooter.vue, BrandMark.vue, BrandSymbol.vue, CulturalMorph.vue, InstallApp.vue, composables/useTheme.ts, main.ts, styles/base.css |
| Datos/metadatos | api/radar.ts, api/discovery.ts, api/pageMeta.ts, api/links.ts, scripts/metadata.ts, vite.config.ts, cinco HTML existentes de entrada |
| Activos/configuración | public/favicon.svg, brand-symbol.svg, cinco PNG en public/icons/, manifest.webmanifest, offline.html, sw.js, sitemap.xml, package.json, pnpm-lock.yaml, eslint.config.js, THIRD_PARTY_NOTICES.md |
| Django visual | apps/api/templates/api/{base,browse,portal,schema,widget,widget_studio}.html; apps/api/static/api/{browse,portal,studio,widget}.css y portal.js; apps/events/templates/events/detail.html y static/events/detail.css |
| Django exposición | apps/events/frontend_assets.py, services/social.py, views.py; api/templatetags/radar_ui.py; api/views.py, nearby_views.py, widget_views.py; radar_api/urls.py, sitemaps.py, cache_control.py |
| Contrato/tests/dependencia | openapi.yaml; test_nearby_filters.py, test_widgets.py, test_frontend_assets.py, test_social.py; requirements.in, requirements.txt, requirements-dev.txt y THIRD_PARTY_NOTICES.md |
| Documentación | design-system.md, este reporte; adiciones de mapa/widget en development.md y widgets-backend.md, compartidos con trabajo concurrente |

Las rutas de componentes y clientes Vue son relativas a `frontend/src/`; las rutas Django a
`backend/`. No se borraron archivos de la base durante esta iteración. Las eliminaciones que ya
aparecían en Git (componentes antiguos, Syne y fotografías) son previas; no se restauraron.
`AGENTS.md` mantiene exactamente su diff previo de 14 inserciones y 13 eliminaciones.
Los cambios de modelos, migraciones, catálogos, despliegue y otros documentos del backend concurrente
no se atribuyen a esta entrega. El estado completo y diff-stat final se guardaron en la evidencia.

## Copy principal nuevo o revisado

| Archivo | Texto | Uso |
| --- | --- | --- |
| HomeHero.vue | La cultura está / en todas partes; En el radar; Eventos del catálogo público | Titular y contexto de eventos reales |
| HomeHero.vue | No pudimos abrir la cartelera; Volver a intentar | Fallo y recuperación |
| AudienceSection.vue | Un lugar para quienes viven la cultura | Audiencias, con seis descripciones y símbolos propios |
| RouteStory.vue | Compartir; Revisar; Encontrar; Conectar | Fases diferenciadas |
| RouteStory.vue | Recorrido ilustrativo · No publica datos ni calcula rutas reales | Límite de la demostración |
| RouteStory.vue | Continuar sin el recorrido | Alternativa al scroll narrativo |
| ValueScenes.vue | Horario; Lugar; Fuente; Abrir ficha completa | Contexto verificable de un evento real |
| SiteConnectionPanel.vue | En diseño; Radar → tu sitio; Tu sitio → Radar | Estado real y trabajo de arquitectura |
| CollaboratePage.vue | CoAfina 2026; Sugerencias; Propuestas; Repo Abierto | Navegación de colaboración |
| CommunityComposer.vue | Revisar propuesta; Editar propuesta | Preparación antes de continuar en GitHub |
| SiteHeader.vue | Abrir mi cuenta; Abrir menú; Cerrar menú | Nombres accesibles |
| AccountPage.vue | La cultura también empieza contigo; Tu espacio cultural; Mi perfil; Equipos | Acceso y panel privado |
| AccountPage.vue | Volver a comprobar sesión | Reintento de lectura privada |
| ContributePage.vue | Autoría y representación; Quién comparte esta información | Relación personal/equipo y responsabilidad |
| ContributePage.vue | Descartar borrador | Acción con confirmación y alternativa Cancelar |
| PageLoadError.vue | No se pudo abrir esta vista; Vuelve a cargar la página | Recuperación sin página vacía |
| InstallApp.vue | Añadir Radar a tu dispositivo | Instalación e instrucciones según navegador |
| portal.html | Primeros pasos y siete temas de documentación | Ayuda a consumir capacidades existentes |

Los nombres, títulos, fechas, recintos, integrantes y resultados del catálogo no se escribieron como
copy ficticio. Las escenas ilustrativas no son registros ni prometen publicar sin moderación.
La tabla agrupa los cambios principales; las cadenas completas se revisan en los archivos anteriores.

## Ampliación coordinada con el chat de backend

Sergio autorizó explícitamente coordinar con «Backend Radar Cultural»; se comprobó la autorización
en ese chat antes de responder. Ese trabajo implementa las API de #21/#22, sus modelos, migraciones,
contratos y pruebas. Esta iteración adapta sólo los componentes y clientes Vue, preservando la
propiedad de los archivos del otro chat. Ningún despliegue queda a cargo de esta iteración.

- Clientes `api/integrations.ts` y `api/proposals.ts`, capacidades opcionales y paneles conectados
  a los endpoints reales. Los flags cierran creación/envío/intercambio; la consulta propia y
  retirada/revocación conservan su vía autenticada. No hay escrituras anónimas.
- CommunityComposer conserva revisión, copia y continuación en GitHub. NativeProposalBoard
  añade lista pública moderada, borradores privados, edición, dos confirmaciones explícitas para
  enviar, descarte lógico y retirada. Guardar o enviar no publica automáticamente ni crea una issue.
- SiteConnectionPanel administra organizaciones verificadas donde la persona es administradora,
  conexiones paginadas, desafío DNS, scopes/caducidad, emisión única, rotación, revocación y actividad.
  El secreto sólo vive en memoria del panel privado; no se usa para peticiones desde el navegador.
- ConfirmAction usa IDs únicos por instancia, cancelación nativa y restauración del foco para
  evitar colisiones entre los diálogos de equipo, propuestas y conexión.
- Se amplió el tipado del contrato existente y EventPage de desarrollo con padre, funciones
  paginadas, obra/artistas, accesibilidad, programa, estados/fechas anteriores, disponibilidad y
  tarifas con moneda explícita. Las tarifas de funciones distintas nunca se suman ni combinan.
- La agenda permite cambiar temporalmente de selección automática a azar, sin borrar gustos.

Evidencia `native-adapters-review.json`: doce vistas, cero desborde/errores JS; propuesta 201,
consentimientos exigidos, envío 200 todavía privado, retirada 200; conexión 201 pendiente sin
credenciales antes de DNS, cancelación y revocación 204. Todas las escrituras usan CSRF.
`adapters-second-flow.json`: edición y descarte lógico (estado privado withdrawn); cuenta con
preferencias → personalized; azar temporal → random; preferencias idénticas; vuelta → personalized;
anónimo por defecto → random. No se publicaron propuestas en GitHub.
`team-positive-review.json`: miembros de organización ficticia, invitación preparada/revocada,
seis vistas sin errores ni desborde. No se envió correo.
`fallback-event-review.json`: seis vistas del fallback con el registro DEMO real de la API,
EUR 12.50, programa y horario Europe/Paris; sólo se sustituyó el HTML de entrada para recorrer Vue.

Las migraciones 0001 de ambas apps y 0002 de auditoría de integraciones se aplicaron sólo tras la
revisión del chat backend y comprobar NAME exacto de SQLite en /tmp. Se creó una organización
FICTICIA · Prueba local DEMO y membresía para la cuenta de prueba, sin eventos nuevos.
La evidencia previa de organización vacía y panel «En diseño» corresponde al estado inicial;
queda sustituida por estos recorridos reales. Los tests backend de 167 eran anteriores a estas
apps: el chat backend valida la suite ampliada y PostgreSQL por separado.

El contraste calculado se entrega en [ui-contrast-2026.md](ui-contrast-2026.md). La selección final
de texto HTML medida antes de esta ampliación tuvo 46 pares y mínimo 6.11:1; los controles nuevos
usan los mismos tokens y se someten al muestreo final. Los bordes de campos se reforzaron para 3:1.

## Cierre de la ampliación

- `credentials-review.json`: proveedor DNS **simulado**, restringido a la organización ficticia
  y example.org en el proceso 8002 temporal. API real de emisión/rotación/revocación, secreto
  oculto por defecto y eliminado al cerrar, sin almacenamiento local. Seis vistas, cero errores
  ni desborde. Las capturas se hicieron sólo después de cerrar el secreto. Todos los tokens
  de prueba y las conexiones quedaron revocados; el doble DNS se retiró.
- `closed-channel-review.json`: con ambos flags realmente false, sin nuevas escrituras ofrecidas;
  consulta propia, retirada de propuesta y revocación de conexión siguen funcionando. Se restauró
  el servidor local con sus flags DEBUG normales; producción no se modificó.
- `group-fallback-review.json`: sólo se reorganizaron temporalmente los tres eventos DEMO existentes
  (una serie y dos funciones), preservando precios, fechas y lugares. API paginada, dos tarjetas,
  enlace al padre y entrada EUR 12.50 separada de entrada libre. Seis vistas sin desborde ni error.
  Los campos parent/event_kind originales se restauraron con Event.save en transacción.
- La primera revisión Django de ese fixture observó ambas horas de funciones en Europe/Paris;
  las fechas de los descendientes usan ahora el mismo Intl del resto de la ficha. El recorrido
  repetido del portal se hizo después de restaurar el fixture, cuando ya no había descendientes.
- `public-proposal-review.json`: una aportación expresamente DEMO se envió desde la UI, recibió
  decisión editorial explícita mediante API de prueba en SQLite y se observó públicamente sin
  identidad, consentimientos ni auditoría privada. Seis vistas sin desborde ni errores. Al final
  su autora ficticia la retiró y el detalle público devolvió 404. No se creó ninguna issue GitHub.
  La cuenta ficticia revisora perdió inmediatamente su permiso temporal de moderación.
- El portal explica propuestas e integraciones en nueve temas y el índice acompaña el scroll;
  la API navegable y las fichas siguen en Django Templates. Los textos describen capacidades
  implementadas y flags, sin prometer activación en producción.
- La agenda móvil compacta su encabezado para acercar los resultados, conserva textos y controles
  de 44 px. Ocho verificaciones de tamaño/tema, incluido 320 px, sin desborde ni error.
- `contrast-adapters-final.json`: 33 pares renderizados de paneles y portal, ninguno por debajo
  del umbral aplicable. Mantienen los mismos tokens de la tabla de contraste.

Nuevos archivos de la ampliación: `frontend/src/api/integrations.ts`, `api/proposals.ts`,
`components/NativeProposalBoard.vue` y `components/EventAdmission.vue`; cambios adicionales en
CommunityComposer, SiteConnectionPanel, ConfirmAction, CollaboratePage, AccountPage, EventPage,
AgendaPage, api/radar.ts, api/discovery.ts, agenda.css y documentación del portal. Ninguna dependencia
nueva en esta ampliación. No se escribieron modelos ni migraciones desde esta iteración.

| Archivo | Copy de la ampliación | Uso |
| --- | --- | --- |
| NativeProposalBoard.vue | Compartidas en Radar; Mis aportaciones; En revisión; Retirada | Estado público y propio según API |
| NativeProposalBoard.vue | Confirma ambas declaraciones para enviar a revisión | Consentimiento explícito, sin auto-publicación |
| NativeProposalBoard.vue | El canal público de aportaciones está temporalmente cerrado | Flag desactivado, conservando consulta propia |
| CommunityComposer.vue | Guardar borrador en Radar | Acción privada previa al envío, sin issue automática |
| SiteConnectionPanel.vue | Dominio pendiente; Activa; Revocada; Intercambio desactivado | Estado observado en API |
| SiteConnectionPanel.vue | Credencial para tu servidor; Cerrar este secreto | Permisos y ciclo de un secreto mostrado una vez |
| SiteConnectionPanel.vue | Última actividad registrada | Incluye operaciones de administración, sin afirmar que hubo sincronización |
| AgendaPage.vue | Selección automática; Explorar al azar; Este cambio es temporal y no modifica tus gustos guardados | Descubrimiento sin destruir preferencias |
| EventPage.vue | Funciones publicadas; Entradas de esta función | Horarios y tarifas independientes |
| portal.html | Propuestas moderadas; Conexiones de sitios | Nuevos temas del contrato público |

Quedan para revisión humana los dispositivos reales, lectores de pantalla, zoom, licencias heredadas,
los datos legales y la activación en producción. La suite ampliada/PostgreSQL y cualquier despliegue
los verifica el chat de backend; este reporte no los atribuye al build frontend.

## Estado final de esta entrega frontend

- Rama observada: `feature/back-front-update`; 229 entradas en Git al guardar el reporte,
  incluyendo cambios concurrentes. `AGENTS.md` conserva su diff base 14/13. No se perdieron
  archivos del manifiesto de línea base. Comparación final en `iteration-files-final.json`:
  52 archivos del snapshot cambiados y 48 archivos frontend nuevos frente al manifiesto.
  Los cambios de documentación concurrente están incluidos en esa comparación, sin atribuirlos.
- `frontend-ready-sha256.json` guarda los 102 archivos fuente/configuración/activos de frontend
  para coordinar el build con el chat backend, excluyendo node_modules/dist. Los artefactos de
  evidencia permanecen en `/tmp/radar-ui-evidence/`; los servicios de revisión usan 5174/8002.
- Formato, lint, tipos y build de frontend correctos; el único aviso de build es el tamaño de
  MapLibre cargado bajo demanda. `manage.py check` y 13 tests de portal, OG y resolución de assets
  pasaron después de las últimas plantillas. La suite completa de 167 y tres omitidos precede
  a las apps nuevas; el chat backend confirma por separado su suite ampliada y PostgreSQL.
- El registro, propuesta pública, propuesta propia, equipo, conexión pendiente, credenciales
  bajo doble DNS, capacidades cerradas, agrupación temporal y agenda por gustos/azar tienen
  evidencia de navegador y de respuesta HTTP. El fixture de agrupación se restauró; la propuesta
  DEMO pública se retiró; sus permisos editoriales temporales se quitaron; credenciales revocadas.
- La navegación de documentación quedó verificada en las seis selecciones de dos temas × tres
  tamaños (`portal-toc-review.json`). El portal ampliado pasó seis vistas por tema.
- No se afirma que el navegador integrado cambiara sus dimensiones: las capturas reales se
  hicieron con Chromium local autorizado. Tampoco se declara integración o despliegue en producción.

Pendiente del propietario: revisión visual del conjunto, licencia del repositorio y fotografías
heredadas, datos legales e instalación/lector/zoom en dispositivos reales. El crédito de diseño
para futuros commits queda reservado a @Abigail0546. No se creó ningún commit, push ni despliegue.
