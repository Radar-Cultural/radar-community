# Sede de funciones del programa: corrección local de #98

El defecto nace antes del JSON-LD: EventScheduleItem no tenía sede y el constructor de
subEvent sólo conocía título y horario. El Place del padre no identifica por sí solo la
sala de una función. La prueba nueva falla en la versión anterior al intentar persistir
place (cinco errores en siete pruebas; evento simple y hojas independientes ya pasaban).

## Implementación

Se reutiliza Place con FK opcional PROTECT, una URL de evidencia y la fecha de confirmación
editorial. La migración agrega tres campos, sin backfill, reasignar PK o migrar URLs.
Admin exige confirmar expresamente sala/datos/fuente. Asignar un Place no basta. Sede
inactiva, online, sin confirmar o modificada después de la confirmación no se emite.
Reasignar sede sin verificar borra la confirmación; los guardados parciales conservan
juntos FK, fuente y sello cuando se verifica explícitamente.

Cada función verificada usa su propio Place en JSON-LD, RDF y microdatos. Sólo se proyectan
sus campos disponibles, sin copiar dirección, coordenadas o nombre de contenedor del padre.
El evento simple conserva su marcado. API, ficha Django y fallback Vue muestran la sede
propia o «Sede por confirmar». Las advertencias de API son google_location_unverified y
google_location_address_missing; no se insertan propiedades inventadas en Schema.org.
Fuentes y sellos de revisión permanecen fuera del DTO público.

Las sedes y sus identidades externas actualizan el cursor y las revisiones de integraciones.
Prefetch evita una consulta por función. No cambió el hash de programa legado. Dado que la
fuente identifica filas por posición, modificar, retirar o renumerar una función con sede
editorial genera conflicto; no le asigna automáticamente esa sala a otra función.

## Antes y después del caso

Referencia técnica aportada por Sergio: [Temporada de Música de Cámara](https://radarcultural.mx/backend/eventos/temporada-de-musica-de-camara-2026/).
No es una URL confirmada por un informe de Search Console. GET público reproduce cuatro
subEvent sin location (#schedule-5 a #schedule-8). No se escribieron datos de producción.

En SQLite aislada, un snapshot de 50eventos públicos conserva UUID, fuentes y programación.
El renglón local de «Diálogos y Danzas» tiene PK 4, distinto del PK 8 público por ser una
importación de revisión independiente. Su PK y @id locales permanecen iguales antes/después.
Sólo ese renglón recibe Sala Sinfónica; los otros tres conservan location ausente. Padre,
fechas y URL no cambian. Véanse [antes](evidence/2026-12-09-schedule-locations/before-subevent.json),
[después](evidence/2026-12-09-schedule-locations/after-subevent.json) y
[comparación](evidence/2026-12-09-schedule-locations/local-report.json).

La fuente indicada es el [programa oficial](https://www.complejocultural.buap.mx/34181/34181/).
La descarga directa falló por su cadena TLS; el caché de una página oficial corrobora el
nombre de sala. La confirmación se simula únicamente en el fixture del caso reportado,
sin presentarla como aprobación editorial real. Dirección y coordenadas se dejaron vacías.
Por eso el ejemplo todavía advierte falta de dirección: no declara completo el requisito
location.address de Google. Una segunda sala FICTICIA en unittest verifica PostalAddress
con calle, localidad, región, país y código postal disponibles, sin atribuirlos a Sala Sinfónica.

## URLs, widgets y descargas

Los renglones EventScheduleItem conservan URL-del-padre#schedule-N y url del padre. No
existen fichas hoja independientes para ellos. [Google pide una URL única centrada en cada evento](https://developers.google.com/search/docs/appearance/structured-data/event#guidelines).
Agregar location no convierte un fragmento en esa ficha; la limitación queda separada y
este bug no abre migración de URLs. Los hijos modelados como Event independientes ya tienen
su propia URL canónica y marcado: dos funciones en sedes distintas se probaron por sus hojas.

JSON-LD, RDF, microdatos y descarga colectiva comparten la proyección corregida. El widget
conserva la sede del evento principal y su enlace a ficha. ICS continúa exportando Event
con sus UID existentes y, en series, los hijos Event; no transforma renglones de programa
en VEVENT nuevos ni promete que un solo VEVENT represente todas sus sedes.

## Verificación local y alcance

433 pruebas SQLite en 76,938 s (16 omisiones), Ruff/check y ausencia de deriva de migraciones.
Incluyen evento simple, programa con dos sedes y una función sin sede, sede sin verificar,
validación/editorial, cambios de sala, guardado parcial, migración heredada y PK/fragmentos,
cursor/revisiones, 1 frente a 9 funciones sin N+1, ingesta idéntica/cambios/retirada/renumeración,
API/HTML/JSON-LD/RDF/microdatos/export, widget/ICS y hojas canónicas de hijos Event.
Frontend pasa formato, lint, tipos, tres archivos Node y build; aviso MapLibre preexistente.
Los binarios PostgreSQL no están instalados aquí: CI PostgreSQL 17 se registrará al observarlo.
No se modificaron imágenes, créditos ni otros avisos de Search Console.

## Paso posterior a un despliegue autorizado

1. Revisar y cargar sedes/fuentes/direcciones comprobadas, sin copiar campos del complejo.
2. Autorizar y desplegar el arreglo con su migración, primero en TEST. No se ejecutó este paso.
3. Tomar una URL afectada del informe real de Search Console, no asumir que la referencia lo es.
4. Probar esa URL exacta en Rich Results Test, revisar el HTML publicado y resolver los pendientes.
5. Solicitar validación únicamente cuando la URL y los datos estén corregidos. La obtención
   de resultados enriquecidos no está garantizada.

La auditoría visual y su corrección de movimiento reducido se llevan por separado. No se
considera toda la UI auditada por un barrido de 50fichas y una muestra visual de 30 casos.
