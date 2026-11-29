# Primer lote real: exclusivamente pruebas

Este importador administrativo no abre escrituras de la API. Rechaza cualquier base distinta
de `radar_community_test` y cualquier origen distinto de `https://test.radarcultural.mx`.
Se ejecuta contra el release ya desplegado y no copia el frontend o backend concurrentes.

Formato: JSON `version: 1`, lista `events`; por registro se conservan identificador externo,
fuente, fecha con zona, sede, atribución, licencia y observaciones de revisión. Los resúmenes
editoriales son originales y se distinguen de los datos de la fuente. No se copian textos
promocionales ni imágenes sin una licencia compatible. Un horario desconocido no se rellena.

Se crean borradores, sedes inactivas y sugerencias Wikidata sin verificar. La ejecución es
atómica e idempotente: una UUID estable evita duplicados; una repetición no sobrescribe
cambios editoriales. No actualiza ni retira automáticamente eventos. Publicar sigue siendo
una decisión editorial distinta, con el flujo de Django Admin y las comprobaciones vigentes.

Antes de aplicar: respaldo, revisión del lote y ejecución sin `--apply` para validar con rollback.
El informe privado queda en el directorio de importaciones de la instancia. El script verifica
que cada borrador queda excluido de `Event.objects.public()`.

El lote aplicado está conservado en [batches/2026-11-29.json](batches/2026-11-29.json),
con procedencia, atribuciones y notas de datos desconocidos. Contiene tres registros reales,
no ejemplos ficticios ni imágenes. Se validó con rollback, se aplicó a pruebas y una segunda
ejecución omitió las tres UUID sin duplicados. El origen de producción fue rechazado por
la guarda. El [informe operativo](../../docs/external-operations.md) registra el estado observado.

Fuentes: [SPARQL Artsdata](https://docs.artsdata.ca/architecture/sparql.html),
[condiciones de procedencia](https://kg.artsdata.ca/doc/contributor-conditions),
[Linked Events Helsinki y licencia](https://api.hel.fi/linkedevents/v1/).

## Carga de 100 y publicación autorizada en test

El propietario pidió posteriormente ver los eventos y medir una carga de 100 de Artsdata.
`publish_test_batch.py` conserva las transiciones editoriales y sólo publica UUID presentes
en el lote revisado, después de comprobar base, origen, fuente y permisos del actor de test.
No cambia visibilidad moderada ni crea equivalencias Wikidata. `run_measured_import.py`
mantiene transacciones de veinte registros, mide SQL y tiempo y permite validar con rollback.

El lote definitivo está en [batches/2026-11-29-artsdata-100.json](batches/2026-11-29-artsdata-100.json).
`prepare_artsdata_100.py` obtiene hechos acotados de los grafos fuente servidos por Artsdata,
valida admisión, offsets y unicidad y conserva las fuentes de zona horaria. `benchmark_http.py`
sólo admite el dominio de test o su loopback, hasta cien solicitudes, cuatro hilos y cuatro
inicios por segundo. Las mediciones no buscan saturar el origen ni superar sus protecciones.
Véase [artsdata-100-test.md](../../docs/artsdata-100-test.md) para resultados y límites.
