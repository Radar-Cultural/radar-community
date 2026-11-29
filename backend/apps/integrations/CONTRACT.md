# ADR #21: sitios de organizaciones como clientes de Radar

Radar mantiene el UUID y la publicación canónica. Un sitio sólo propone versiones de sus
propias funciones; la recepción nunca publica. La revisión en Admin puede aceptar y publicar,
rechazar o aprobar una retirada. Cada decisión conserva actor, fecha, versión y hash de payload.
Una revisión de Radar posterior al último estado conocido impide sobreescribir silenciosamente.

La gestión pertenece a administradores activos de organizaciones verificadas y usa sesión+CSRF.
El dominio es un hostname público DNS, sin IP, puerto, rutas, credenciales ni nombres locales.
Se prueba control con TXT en `_radar-verification.<domain>` consultando exclusivamente un
proveedor DoH fijo por HTTPS, sin redirecciones, timeout y respuesta acotada. Radar nunca
descarga una página del cliente ni sus enlaces; esa frontera elimina el vector SSRF de origen.
La prueba DNS caduca tras 30 días y debe repetirse antes de emitir o usar credenciales nuevas.

Los clientes servidor-a-servidor usan secretos opacos aleatorios, almacenados sólo como hash,
mostrados una sola vez en respuestas privadas de emisión/rotación. Ámbitos explícitos
`events:propose` y `events:sync`; vida entre uno y 90 días (30 predeterminados). Caducidad,
revocación de organización/conexión/credencial o pérdida de membresía administrativa del emisor
impiden nuevos accesos. La rotación revoca atómicamente el secreto anterior. No se usa OAuth
ni se importan identidades o credenciales de Luna. Ningún secreto va a VITE, iframe o localStorage.

El contrato exacto previo al código es `openapi.fragment.yaml`, para integrar en OpenAPI central.
Los recibos usan `origin_id` estable, revisión positiva y `base_radar_revision`. Una versión
idéntica reintentada no crea duplicados; misma revisión con otro payload o base obsoleta da 409.
Las URLs fuente pertenecen al dominio verificado; enlaces virtuales sólo aceptan HTTPS público.
Las propuestas se validan con los mismos campos de borrador y permisos de representación.

La publicación editorial aplica datos en una transacción, conserva UUID e historial y deja
decisiones explícitas borrador/revisión/publicación. Una retirada aprobada archiva el evento.
No se sobrescribe contenido oculto/retirado por moderación. El feed propio usa un registro durable
de cambios, cursor firmado por integración y límite de 50; vuelve a evaluar `Event.objects.public()`
en cada lectura, entregando retirada sin título/datos internos si ya no es público. La paginación
fija un límite superior por recorrido; los clientes hacen upsert por origin_id/UUID/revisión,
reintentan con el mismo payload y conservan cursor sólo después de aplicar cada página.

`SiteEventDraftInput` extiende el borrador con `event_status` opcional: programado, cancelado,
aplazado o reprogramado. Un cambio de estado del sitio sólo llega al catálogo tras revisión;
omitirlo conserva el estado de una función existente. Reprogramar conserva UUID y añade el
historial de inicio anterior. Cancelar/aplazar no equivale a archivar: se conserva la ficha
pública con su estado, y descubrimiento respeta su elegibilidad habitual. El borrador personal
de la API existente no cambia con esta extensión de clientes de organización.

La revocación de una conexión es terminal en esta versión: conserva dominio y auditoría,
y ese par organización/dominio no puede darse de alta otra vez desde el API. La rotación de
credenciales y la reverificación DNS sí existen mientras la conexión siga vigente. Reactivar
una conexión revocada requiere una decisión y contrato posteriores; no se simula en el panel.

Cuotas: diez conexiones por organización, cinco credenciales activas por conexión, 100 propuestas
por día, 10 000 vínculos por conexión; cuerpo máximo 40 KiB; historial paginado. No hay escritura
anónima. El widget dinámico sin organización sigue usando selección de UUID públicos; no se
expone created_by ni se crea un canal público personal por inferencia.

Privacidad y conservación: payload, emisor y decisiones sólo en gestión editorial/cliente propio;
actividad del panel sólo muestra operación, origin_id y resultado, sin secretos, correos o payload.
No se guarda el Authorization recibido. Las propuestas pendientes/rechazadas se conservan 180 días;
las aceptadas y cambios/tombstones se conservan para reconciliación mientras exista la conexión.
La limpieza administrativa elimina sólo payloads de propuestas cerradas antiguas, nunca UUID ni
retiradas. Revocar una conexión preserva su auditoría y permite al administrador inspeccionarla.
La eliminación legal y datos del responsable siguen el procedimiento de privacidad vigente.

`SITE_INTEGRATIONS_ENABLED` es falso por defecto: GET de gestión comunica `enabled=false` y estado
`disabled`; crear/verificar/emitir/proponer se deniega, conservando revocación administrativa.
No se declara «activa» una conexión inexistente. La bandera no sustituye el servicio: todas las
operaciones y decisiones se prueban habilitadas en un entorno aislado y no se habilitan en
producción hasta completar los requisitos legales reales. Las migraciones son aditivas.

## Orden transaccional del journal (decisión previa al cambio de bloqueo)

Todos los escritores que afectan datos públicos y generan SiteChange usan una transacción
con el bloqueo global de eventos existente ANTES del primer SQL mutable. Se extiende ese
protocolo a saves de catálogos, organización, obra, intérprete, programa e identidad, y a
pre_delete y pre_* de relaciones M2M. El helper importa el bloqueo de forma perezosa para
evitar ciclos entre catalog/accounts/events. No cambia campos ni migraciones heredadas.
El orden es global de eventos → organización/conexión → evento/vínculo. El journal asigna
PK dentro de esa misma transacción y retiene el bloqueo hasta commit: otro escritor no
puede confirmar un PK posterior mientras un aviso anterior sigue sin confirmar. El cursor
no puede saltarse esa transacción. `on_commit` no se usa como sustituto durable de escritura.
El cambio y su aviso se revierten juntos. Se prueban dos conexiones PostgreSQL reales, no
SQLite como evidencia de concurrencia. QuerySet.update/bulk_update/SQL directo siguen siendo
vías no admitidas para modificar publicaciones o relaciones culturales.
