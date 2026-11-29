# Importación real y medición de 100 eventos en pruebas

Comprobación del 29 de noviembre de 2026. Destino exclusivo: `radar_community_test`,
`https://test.radarcultural.mx`. Producción conservó **cero eventos**.

## Visibilidad y datos

Los tres eventos iniciales no aparecían porque estaban en borrador y sus sedes inactivas.
El propietario pidió verlos en la plataforma y ampliar la prueba. Se publicaron mediante
las transiciones autorizadas borrador → revisión → publicado, conservando decisiones
editoriales y activando las sedes, sin modificar el filtro público.

Después se importaron **100 funciones reales únicas de Artsdata**, distribuidas en
**40 ciudades canadienses**. Test terminó con **103 eventos publicados**. El lote íntegro,
con fuentes, tarifas y evidencia de zona horaria, está en
[2026-11-29-artsdata-100.json](../ops/event_imports/batches/2026-11-29-artsdata-100.json).

Se consultaron los grafos originales servidos por el endpoint oficial de Artsdata. El núcleo
canónico no incluía las condiciones de entrada necesarias; no se interpretó su ausencia
como gratuidad. Se seleccionaron nombres, organizadores explícitos, dirección, fechas con
offset y tarifas o gratuidad declaradas. Los resúmenes son originales: no se copiaron textos
promocionales ni imágenes. Las licencias y condiciones de procedencia siguen siendo relevantes
para cada contenido, aunque sus hechos se sirvan desde Artsdata.

La selección descartó fechas pasadas, finales inválidos, horarios ambiguos, discrepancias de
offset, admisión desconocida y duplicaciones entre proveedores. La zona IANA procede de sedes
Artsdata en la misma ciudad y país y se contrastó con el offset del inicio. No se confirmaron
identidades Wikidata automáticamente. Sesenta registros del lote tienen coordenadas de fuente;
los demás conservan dirección, sin fabricar una posición para el mapa. No se inventaron idioma,
accesibilidad específica, disponibilidad de entradas ni finales desconocidos.

## Importación y recursos observados

Se hizo un respaldo previo y una validación con rollback. La carga se ejecutó fuera de los
workers HTTP, en **cinco transacciones de 20 eventos**, preservando validaciones e historial.
La publicación del lote quedó en una transacción independiente. Las guardas rechazan una base
u origen distintos de test. No hay un endpoint público de importación masiva.

| Medición | Resultado |
| --- | --- |
| Crear los 100 borradores | 1,8462 s |
| Revisar/publicar los 100 | 3,3702 s |
| Total de carga y publicación | 5,2177 s |
| CPU del proceso administrativo | 3,8852 s |
| Máximo RSS del proceso administrativo | 64 928 KiB, aproximadamente 63,4 MiB |
| Sentencias SQL, incluidas validación e historial | 6 398 |
| Tiempo acumulado de ejecución SQL | 2,0702 s |
| Sentencia individual más lenta | 5,439 ms |
| Tamaño de la BD antes/después | 11 138 739 / 11 892 403 bytes |
| Repetición del mismo lote | 0 creados, 100 omitidos, 0 publicaciones nuevas; 0,5315 s |
| Reinicios del servicio de test | 0 |

La memoria del servicio HTTP pasó de aproximadamente 69,2 a 75,4 MiB después de las lecturas;
su pico observado fue 78,4 MiB. Son mediciones puntuales, no una prueba prolongada de fugas.
Una página de cinco eventos y otra de veinte ejecutaron **nueve consultas SQL cada una**:
en estas muestras no creció el número de consultas por cada evento serializado.

Se ejecutó además el respaldo local ya configurado después de la carga; terminó con
`Result=success` y `ExecMainStatus=0`. No se usa R2.

## Flujo HTTP por Cloudflare

Cada recorrido efectuó 40 solicitudes entre listado de 20 y cinco eventos, descubrimiento
y proximidad: máximo cuatro solicitudes en curso y lanzamiento limitado a cuatro por segundo.
Son cargas acotadas de diagnóstico, no un límite de capacidad del servidor.

| Ruta | Mediana / p95 con 3 eventos, HTTPS | Mediana / p95 con 103 eventos, HTTPS | Mediana / p95 en origen con 103 |
| --- | --- | --- | --- |
| Listado, página de 20 | 244 / 441 ms | 446 / 628 ms | 81 / 104 ms |
| Listado, página de 5 | 257 / 542 ms | 382 / 535 ms | 70 / 98 ms |
| Descubrimiento, página de 12 | 263 / 349 ms | 362 / 590 ms | 95 / 210 ms |
| Proximidad, página de 20 | 272 / 393 ms | 402 / 558 ms | 85 / 90 ms |

Los tres recorridos sumaron **120 respuestas HTTP 200 y cero errores** de estado o formato.
Después de cargar, la mediana global por HTTPS fue **384,65 ms**, el p95 **557,953 ms** y
el máximo **627,5 ms**. El listado usa páginas de 20; no descarga los 103 eventos a la vez.
Cada solicitud de esta herramienta abre su conexión: incluye TLS, red, Cloudflare, túnel,
Nginx y aplicación. No atribuir toda diferencia de tiempo a Cloudflare ni extrapolarla a
conexiones persistentes de un navegador o a otro volumen de tráfico.

Se observaron:

- Túnel dedicado `RC Tunnel` con estado `healthy` mediante la API de Cloudflare.
- `CF-Ray` en las 80 respuestas HTTPS medidas; API `DYNAMIC` y `Cache-Control: no-store`.
- Reglas vigentes limitadas a los dominios Radar: API fuera de caché y estáticos elegibles.
- Dos lecturas del JavaScript del frontend con `CF-Cache-Status: HIT`.
- Recorrido completo de seis páginas: 103 UUID únicos, sin campos internos de cuentas o revisión.
- JSON-LD, RDF/XML e iCalendar de un evento nuevo: HTTP 200 a través del dominio de test.
- Navegador real: agenda con «103 eventos», segunda página con contenido distinto y vista del
  mapa con lista paginada de eventos. La captura visual del mapa no se completó al desconectarse
  el navegador; no se declara comprobada la representación de todos sus marcadores.

Estas comprobaciones verifican el recorrido de lectura cultural por Cloudflare. No resuelven
la comprobación pendiente del Worker de alertas descrita en [external-operations.md](external-operations.md).
No se cambió DNS, túnel, WAF, caché, límites, código de aplicación ni el build frontend concurrente.

## Reproducción y límites

Herramientas administrativas en `ops/event_imports/`: preparación acotada de hechos públicos,
importación de hasta veinte registros por transacción, publicación sólo de las UUID del lote y
medición HTTP limitada exclusivamente a test. Los scripts pasan Ruff y compilación Python.
Las comprobaciones reales incluyeron rollback PostgreSQL, deduplicación de sedes, transiciones
editoriales, repetición idempotente y separación de producción. No se crearon commits ni PR.

Los resultados brutos y el resumen de importación están en
[evidence/2026-11-29-100](../ops/event_imports/evidence/2026-11-29-100).
El informe de selección conserva los motivos de descarte. Los snapshots de consultas fuente
están en `/tmp/radar-artsdata-100/` durante esta sesión; el lote final con su procedencia se
conserva en el repositorio y en el directorio administrativo del servidor. Los snapshots se
archivaron también en `/opt/radar-community/operations/event-imports/radar-artsdata-100-provenance.tar.gz`.
Las páginas agregadoras se identifican como «Página fuente», sin presentarlas como páginas
oficiales del organizador.

Con este catálogo y esta carga, el origen respondió sin errores ni reinicios. Una importación
mucho mayor o tráfico sostenido requieren otra medición: la Raspberry sigue siendo un único
origen y Cloudflare no aumenta por sí mismo la capacidad de escritura de PostgreSQL.

Fuentes oficiales: [endpoint SPARQL de Artsdata](https://docs.artsdata.ca/architecture/sparql.html)
y [condiciones de procedencia](https://kg.artsdata.ca/doc/contributor-conditions).
