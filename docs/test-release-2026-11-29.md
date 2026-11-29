# Primera activación de test · 29 de noviembre de 2026

Este informe conserva la primera entrega (110 publicaciones, canales cerrados).
El estado posterior de 210 eventos, mapa, registro e imágenes está en
[actualización de TEST](test-map-accounts-2026-11-29.md).

## Alcance observado

`20261129-coafina-test-final` activado sólo en **test.radarcultural.mx**.
SHA256 del paquete: `72826bbf87cca5585c3d5f7eca1fee0085e17ee8294f3ffe0b81572cbb279e8a`.
Producción y el enlace global permanecieron en `20261129-verified-8006f58`.
La unidad test usa su enlace propio persistente; sólo se migró `radar_community_test`.
No se cambiaron otros despliegues, no se activó R2 ni el cron pausado de operaciones.

El gate sobre clon heredado conservó 37 tablas y 688 filas originales sin cambios ni
borrados, con 12 tablas nuevas. La activación real también confirmó conservación antes
de cambiar enlaces. Se respaldó test y se aplicaron migraciones aditivas de harvesting,
integraciones y propuestas. El reporte privado de activación registra `test_only`,
`database_rows_preserved=true`, `global_current_changed=false` y salud loopback correcta.
Las escrituras públicas permanecen cerradas mediante sus flags; la ingesta editorial se
habilitó únicamente en el proceso CLI autorizado, sin abrir la API al público.

## Importaciones reales

Catálogo público final: **110 eventos = 100 Artsdata + 7 Luna + 3 existentes**.

- Artsdata: lote revisado de 100 ya existente; repetición idempotente con 0 creados,
  100 reconocidos y 100 ya públicos. 0,5038 s total, 312 SELECT, 0,1998 s SQL,
  consulta más lenta 1,574 ms y memoria máxima 69 424 KiB. Esto mide repetición,
  no el coste de insertar cien nuevos ni capacidad ilimitada. La medición de creación
  anterior está en [Artsdata 100](artsdata-100-test.md).
- Luna: siete eventos reales aceptados y publicados tras revisión individual; cuatro
  horarios internos conservados en la Temporada de Música de Cámara. Se usaron hechos
  CC0 del archivo público legacy, direcciones explícitas y resúmenes factuales propios.
  Se excluyeron entradas sin moneda y ubicaciones incompletas; no se copiaron cuentas,
  imágenes ni descripciones promocionales. Cinco eventos son históricos o de término
  desconocido; se conservaron las fechas originales. El exportador nuevo v1 respondió
  200 sin elementos en el momento de la comprobación.
- El [lote Luna y CLI restringido](../ops/event_imports/luna-reviewed-puebla/README.md)
  permiten reproducir la revisión sin duplicar identificadores. No ejecutar contra producción.

## Código, CI y dominio público

El candidato pasó 284 casos SQLite (10 específicos PostgreSQL omitidos), la suite
PostgreSQL (dos exclusivos SQLite omitidos), diez casos de concurrencia PostgreSQL y
los controles frontend de formato/lint/tipos/build. El manifiesto de 102 fuentes frontend
se mantuvo congelado. Los PR backend y frontend pasaron CI en GitHub.

Comprobación HTTPS desde fuera del servidor: portada, API, exportación JSON-LD, ficha HTML,
JSON-LD individual y RDF respondieron 200. Catálogo count110, cuatro subEvent y XML válido.
Cloudflare entregó `DYNAMIC` y la API `Cache-Control: no-store`; las solicitudes individuales
tardaron 1,026–1,991 s en ese recorrido. No es una prueba estadística de carga ni atribuye
la latencia íntegra al backend. Véase [evidencia HTTP](../ops/event_imports/evidence/2026-11-29-final/public-https.json).
El User-Agent genérico de urllib recibe 403 en el borde; la identificación
`Radar-Cultural-Verification/1.0` recibe 200 sin modificar protecciones.

La evidencia responsive del frontend se registra por separado en
[revisión UI](ui-followup-2026-11-29.md). La guía de
[Wikidata y Linked Open Data](wikidata-lod-verification.md) ofrece ejemplos reales y URLs.

## Límites pendientes

Responsable legal y aviso integral siguen pendientes antes de abrir cuentas/contribuciones.
Identidad compartida y estado personal centralizado siguen como arquitectura pendiente.
#25–#29 se difirieron expresamente. El consumo definitivo del contrato nuevo v1 de Luna
requiere elementos aprobados en su exportador; el éxito del archivo legacy no lo sustituye.
