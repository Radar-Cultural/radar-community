# Copias externas, alertas e importación real de pruebas

Estado observado el 29 de noviembre de 2026. Se mantienen los dos servicios y bases
PostgreSQL del despliegue descrito en [production-runtime.md](production-runtime.md).
Esta ampliación no cambia código frontend ni publica el trabajo concurrente de otros agentes.

**Actualización posterior del catálogo:** el propietario pidió hacer visibles los eventos y
probar una carga real de 100 desde Artsdata. Los tres iniciales y los 100 nuevos quedaron
publicados sólo en test: **103 públicos, producción cero**. El historial inicial de borradores
se conserva abajo; las mediciones y comprobaciones posteriores están en
[artsdata-100-test.md](artsdata-100-test.md).

## Alertas y respaldo externo

Se creó una política Cloudflare **Radar Cultural - estado del tunel dedicado**, activa y
filtrada exclusivamente por el ID del túnel de Radar. El destinatario indicado por el
propietario, `radarcultural.mx@gmail.com`, ya aparece verificado en Cloudflare.

Se preparó un remitente aislado, `monitor@alertas.radarcultural.mx`, con SPF, DKIM y DMARC
en ese subdominio. No se sustituyeron MX ni políticas del dominio raíz. Cloudflare aceptó
y encoló el correo de prueba; esto no acredita que aparezca en la bandeja de entrada.
La prueba de la política nativa devolvió HTTP 500 del proveedor, por lo que no se declara
probada su entrega ante una caída real. No se interrumpió el túnel para simular un fallo.

El respaldo cifrado y el monitor independiente están implementados en
`ops/cloudflare_radar/`. Sus comprobaciones locales pasan: ocho casos del Worker y tres
del cifrado/descifrado en la Raspberry. Cubren permisos separados, inmutabilidad, tamaño,
errores consecutivos, recuperación, alteración de archivos, llave incorrecta y conservación
de archivos preexistentes. Esas pruebas no equivalen a despliegue ni recuperación desde R2.

**R2 aplazado por el propietario:** no se usa ni se activó R2. La API devolvió error 10042
y la página de alta mostró falta de permiso. No existe un bucket ni una copia en R2.
`BACKUP_ENABLED=false` en el Worker y `backup_enabled=false` en la Raspberry. No se instaló
el paso de subida externa del servicio de respaldo. El 29 de noviembre el propietario
limitó el trabajo posterior a importación y reporte de Wikidata/LOD.

Antes de ese cambio de alcance sí se desplegó `radar-community-operations`, con dominio
exclusivo `ops.radarcultural.mx`, namespace KV `radar-community-operations-state` y binding
de correo limitado al destinatario autorizado. El heartbeat cada tres minutos fue aceptado
y la unidad terminó correctamente en varias ejecuciones. El endpoint privado de prueba
del Worker aceptó el envío de correo. Esto no demuestra recepción en la bandeja de entrada.

El cron de cinco minutos está activo, pero **no se declara verificado**: su primera ejecución
marcó fallos de ambas API, aunque las consultas HTTPS normales devolvieron 200 y JSON paginado.
La causa de esa diferencia está pendiente. Los cambios locales de diagnóstico (`/check` y
detalle de comprobaciones) no se desplegaron. La revisión automática rechazó tanto pausar
el cron como actualizar el Worker al recibir el nuevo alcance del propietario; no se
intentó eludirla. Puede producir avisos incorrectos hasta revisar o pausar ese monitor con
autorización. Esta limitación no cambia el contenido ni la disponibilidad comprobada de las API.

El diseño usa un bucket privado exclusivo, archivos AES-256-GCM, llave de recuperación
fuera de Cloudflare, retención de 31 días y dos nombres inmutables por día de hasta 80 MiB.
Un token de carga no puede descargar los respaldos. La recuperación usa otro token que
se conserva fuera de la Raspberry. El monitor está preparado para comprobar la antigüedad
del respaldo cuando se active expresamente; por ahora declara `backup_status=pending_activation`.

Las claves se guardaron con permisos 0600 en el equipo del propietario, en
`~/.local/share/radar-cultural/raspberry-20261129/cloudflare-operations.private.json`.
La llave AES de la Raspberry está fuera del directorio de configuración incluido en los dumps.
Los secretos no se escribieron en el repositorio.

R2 Standard incluye actualmente 10 GB-mes, un millón de operaciones clase A y diez millones
clase B al mes; la cuota es compartida por cuenta. No es una tarifa plana ni un límite de
facturación. Véanse [precios](https://developers.cloudflare.com/r2/pricing/) y
[requisito de alta](https://developers.cloudflare.com/r2/get-started/).

Si el propietario retoma R2, se deben crear sólo los recursos de Radar, configurar el ciclo
de vida, añadir su binding al Worker y hacer una subida real, descarga, descifrado autenticado
y restauración en una base temporal. Sólo entonces se activa la subida programada. Primero
debe resolverse también la comprobación de API del monitor, sin interrumpir los servicios.

## Eventos reales: sólo en la base de pruebas

El propietario limitó expresamente esta importación a `test.radarcultural.mx`. Se creó un
lote de tres borradores reales, con UUID estables, fuente y resumen editorial original:

| Evento | Fecha local | Ciudad | Fuente primaria |
| --- | --- | --- | --- |
| Sir András Schiff · L'absolu Bach | 30-11-2026, 19:30 | Montréal, Canadá | [Place des Arts](https://www.placedesarts.com/evenement/sir-andras-schiff-labsolu-bach) |
| Derek Edwards · Oxy Moron (Part Two) | 30-11-2026, 19:30 | Owen Sound, Canadá | [Roxy Theatre](https://roxytheatre.ca/shows/derek-edwards-oxy-moron-part-two/) |
| Encounters Club · UMO Helsinki Ensemble: Latin jazz | 04-12-2026, 21:00 | Helsinki, Finlandia | [Helsinki Philharmonic Orchestra](https://helsinginkaupunginorkesteri.fi/en/node/4374) |

Los dos primeros se localizaron en Artsdata y se contrastaron con sus páginas oficiales.
El tercero procede de la API oficial [Linked Events](https://api.hel.fi/linkedevents/v1/),
cuya licencia de datos CC BY 4.0 se conserva como atribución. No se copiaron textos
promocionales, imágenes `event_only`, disponibilidad de entradas ni finales de función
desconocidos. Los resúmenes editoriales originales se distinguen de los datos de las fuentes.

Se ejecutó primero una validación con rollback. Al aplicar, se crearon tres borradores,
tres sedes inactivas y dos sugerencias Wikidata; una repetición omitió las tres UUID sin
duplicarlas. Producción conservó **cero eventos**. En esa etapa inicial, pruebas tenía
**tres borradores y cero eventos publicados**; ésa era la causa de que no aparecieran
en su agenda anónima. Su publicación posterior autorizada se registra en el informe enlazado.

La revisión se realiza en el [Admin de pruebas](https://test.radarcultural.mx/backend/admin/events/event/).
La publicación posterior pasó por las transiciones editoriales y activó las sedes.
Las coordenadas canadienses proceden de los candidatos Wikidata y todavía
no se presentan como correspondencias verificadas. El informe privado está en
`/var/lib/radar-community/test/imports/real-events-20261129.json` y el lote fuente en
`/opt/radar-community/operations/event-imports/reviewed-batch.json`.

El importador de `ops/event_imports/` rechaza cualquier base u origen de producción,
es atómico y conserva cambios editoriales en sus repeticiones. No abre un endpoint de
escritura anónima ni crea cuentas o perfiles de organizaciones a partir de proveedores.
El lote con sus atribuciones y observaciones se conserva también en
`ops/event_imports/batches/2026-11-29.json`. Una petición pública JSON-LD al borrador de
Schiff devolvió 404: la publicación sigue cerrada hasta su revisión editorial.

## Wikidata e issues

Wikidata está conectado para búsqueda editorial acotada, con caché, control de fallos y
revisión de correspondencias. Radar no escribe en Wikidata. Sólo una identidad revisada
y verificada puede alimentar `sameAs`. Artsdata conserva sus propios identificadores;
no se convierten en QID ni sustituyen las UUID de Radar.

Una consulta ejecutada desde el release de pruebas devolvió `Q3280275`, nombre, descripción,
tipo `Q153562` y coordenadas para «Maison symphonique». En esa etapa la base confirmó tres
borradores, cero públicos, dos identidades sugeridas y cero verificadas. Esta prueba acredita
la consulta real de Wikidata; no acredita una correspondencia humana ni publica `sameAs`.

La exportación Schema.org JSON-LD y RDF/XML está implementada para publicaciones públicas.
Los borradores importados no se exponen en esos formatos. El importador administrativo es
puntual: no es un conector periódico Artsdata/Helsinki, ni un sincronizador de cambios o
retiradas. No hay escritura a Wikidata, copia de Commons o integración OLE en este lote.

La consulta directa de GitHub confirmó abiertas #5, #12, #13, #14, #15, #17, #18 y #19.
Las partes backend desplegadas y sus pruebas están en [backend-acceptance.md](backend-acceptance.md).
Las issues mixtas no se cierran por completar sólo su backend. No hay un PR de esta entrega;
los PR abiertos observados son de dependencias. No se crearon commits ni se cerraron
issues sin el paso de revisión exigido por AGENTS.md. La nueva #21 también permanece fuera
de este despliegue y necesita su propia implementación y revisión.
