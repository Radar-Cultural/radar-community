# Exploración del mapa — 8 de diciembre de 2026

Implementa #69. El mapa conserva MapLibre y el fondo de OpenStreetMap. Se simplifica
la navegación sin cambiar el contrato, añadir dependencias o cargar todo el catálogo.

## Uso y límites

- Buscar ciudad/recinto del catálogo, usar ubicación y elegir un punto son las acciones
  iniciales. La selección es de una sola vez: después se puede arrastrar el punto,
  volver a elegir o introducir coordenadas sin autorizar ubicación.
- Al elegir un punto aparecen radio y «Quitar punto». El radio real sigue limitado a
  500 km, con círculo geodésico y encuadre; la distancia no es una ruta por calles.
- «Ajustar búsqueda» reúne cantidad (1–100), próximos 7/30/90 días y orden. Sólo
  «Aplicar cambios» consulta; cancelar restaura los valores aplicados. Cambiar radio
  sí actualiza inmediatamente la zona. Las listas siguen paginadas: agrupaciones y
  puntos representan exclusivamente la página cargada, no el total del catálogo.
- El recorrido mundial y el cercano muestran funciones, con aviso de cancelación,
  aplazamiento o reprogramación. Los eventos sin coordenadas conservan acceso por lista.
- «Opciones del mapa» reúne modo compatible/avanzado, pantalla completa si está
  disponible y desplazamiento mediante botones. Más/menos siguen visibles. El modo
  compatible permite Ctrl+rueda, teclado y gesto horizontal; el gesto vertical sigue
  disponible para la página. Grupos y detalles conservan Escape y retorno del foco.
- La ubicación sólo se pide por acción explícita y se redondea a dos decimales antes
  de consultar. Una respuesta tardía del permiso no sobrescribe un punto elegido ni
  vuelve a activar una zona eliminada. No se guarda en localStorage ni en el perfil.
  Las coordenadas elegidas se envían al API y las teselas visibles al proveedor del
  mapa; se mantiene el aviso de privacidad vigente.
- Las animaciones del motor y los puntos respetan tanto el sistema operativo como
  el ajuste de accesibilidad de Radar. No se reduce el contenido al desactivarlas.
- Controles, instrucciones y errores del recorrido están disponibles en ES/EN/FR/PT;
  títulos y descripciones de las fuentes conservan su idioma original.

## Verificación local

Instalación con lock congelado, formato, lint, tipos y build correctos. Se mantiene el
aviso previo del chunk MapLibre. Ruff, comprobación Django y ausencia de migraciones
correctos; 328 pruebas SQLite sin fallos (10 omisiones del motor/entorno).

Chromium 159: 1440×900, 768×1024 y 390×844, claro y oscuro; filtros sin consultas
prematuras, paginación, grupos por teclado, modal, arrastre, círculo 500 km y modo 2D.
Sin desborde, errores JS ni HTTP inesperados. Además: 320 px, permiso denegado,
WebGL desactivado y ubicación simulada con el permiso nativo. API real contra SQLite
separado con los únicos tres `seed_demo_events` rotulados DEMO. Cada contexto usa una
IP de documentación distinta en el proxy local para aislar la cuota de pruebas; no se
modifica throttling ni configuración del servidor público.

Brave 158, perfil temporal: mapa avanzado con worker y grupos, zoom real Ctrl+rueda,
coordenadas, teclado y gesto táctil horizontal en 2D. Un callback GPS deliberadamente
retenido no reemplaza una elección posterior. Una respuesta 503 simulada una sola
vez muestra reintento y recupera datos reales con 200. No se usó ni alteró el perfil
personal de Brave de Sergio; no se atribuye una causa única a aquel fallo original.

[Recorridos Chromium](evidence/2026-12-08-map-beta/review.json) y
[Brave y errores controlados](evidence/2026-12-08-map-beta/edge-review.json).
Browser plugin no disponible en esta sesión; se usó Playwright instalado temporalmente,
sin incorporarlo como dependencia de Radar. El build no equivale a prueba pública:
CI y activación se registrarán al observarlas.

## Fondo cartográfico

El motor MapLibre y la fuente del fondo son decisiones distintas. No se cambió de
proveedor sin confirmar uso comercial, atribución, cobertura global y continuidad al
agotar cuota. Las alternativas basadas en OSM no eliminan OSM como fuente de datos.
Cambiar el proveedor no es necesario para esta simplificación de controles. No se
creó ninguna cuenta, cuota facturable o dependencia de otro servicio.

## Publicación observada

PR [#70](https://github.com/Radar-Cultural/radar-community/pull/70), CI verde e
integrado como `c1cf21b078faed8c75f362600a6847a2385cdf77`. Se usó únicamente el bypass
de revisión autorizado por Sergio; las reglas de protección no cambiaron. CI de main
verde antes de activar producción.

Release `20261208-map-beta-1224802` activa primero en TEST y luego en producción.
Respaldo local correcto, cero migraciones/importaciones; se conservaron los 258/50
registros, flags y configuración salvo la ruta de estáticos de cada release. Quedaron
assets anteriores y release previa para rollback. No se tocaron otras aplicaciones,
Nginx, Cloudflare ni unidades systemd; sólo se reinició cada servicio de Radar.

Ambos dominios pasaron 1440/768/390 en claro/oscuro: mapa avanzado y compatible, filtros,
paginación y coordenadas reales de un evento del catálogo; círculo de 500 km y widget oscuro
con opciones contenidas dentro del mapa. Sin desborde ni errores JS/HTTP inesperados.
API 200/no-store/Cloudflare DYNAMIC, assets 200, OG 200 PNG con agente de Facebook, TEST
noindex y producción indexable. No se escribieron datos ni se crearon cuentas en esos
recorridos. No equivalen a una prueba de carga, entrega push ni validación de todas las
extensiones/configuraciones del perfil personal de Brave.

Evidencia: [TEST](evidence/2026-12-08-map-beta/public/test.json),
[producción](evidence/2026-12-08-map-beta/public/production.json),
[HTTPS](evidence/2026-12-08-map-beta/public/https.json) y
[build compilado](evidence/2026-12-08-map-beta/compiled.json).

Artefacto SHA256: `4fc98bfe1bdeb83a8c25b323bea2cd381d48167ea65b8421880fd0049d5967c8`.
Manifiesto SHA256: `ed7d84a40aee103303f7c787f625a145acdaf32f8ef33a6b5a3fe01b73ce440b`.


La inspección visual posterior a esos recorridos detectó marcadores desplazados por
la eliminación de una clase de MapLibre y encuadre entre continentes. Se corrigió
separadamente en [#71/#72](map-viewport-fit.md). Por ello la evidencia anterior de
mapa cargado no debe interpretarse como comprobación de posición de todos los puntos.
La evidencia de #72 también cuenta eventos representados y detecta recortes.
