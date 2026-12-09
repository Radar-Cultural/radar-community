# Integración cultural con Luna

La portada de Radar incorpora un contexto local optativo descrito en
[home-discovery.md](home-discovery.md). No transfiere a Luna coordenadas, gustos o sesión;
los consumidores actuales conservan el descubrimiento general y la lectura pública.

## Frontera de responsabilidades

La navegación institucional opcional (#127) no cambia esta frontera. La capacidad
pública `institutional_enabled` sólo informa de disponibilidad de la instancia; no
concede a Luna ni a otro cliente identidad compartida o acceso a agendas privadas.
La persona entra al módulo mediante su sesión propia de Radar y éste revalida correo
y membresías. Las integraciones culturales y el widget público siguen siendo canales
separados. Véase [acceso a agendas institucionales](institutional-navigation.md).

Radar Cultural será la fuente canónica de categorías, públicos, lugares, organizaciones, eventos, horarios, licencias y estado editorial público. Por decisión del propietario, también será la fuente principal de preferencias culturales, favoritos, asistencia, notificaciones y recordatorios. Luna será un consumidor de esos datos y conservará únicamente funciones propias de su presentación y contexto académico. Las operaciones privadas de sesión propia existen localmente; la identidad compartida y el acceso privado de clientes externos siguen pendientes; el inventario de brechas está en [Radar como API central](radar-api-central-gap.md).

No se copia a Radar la personalización visual de tarjetas ni se trasladan tokens OAuth, suscripciones push o historiales personales desde la base de Luna. Si Radar ofrece esos canales en el futuro, necesitará consentimiento y conexiones propias. Tampoco se importan automáticamente eventos actuales: cada publicación necesita fuente y revisión.

## Identidad y sincronización

1. Luna agrega a su evento consumido un `radar_event_id` UUID único y un `radar_updated_at`.
2. La carga inicial recorre `/api/v1/events/` con paginación.
3. Las cargas siguientes consultan `updated_since`, ordenadas por `updated_at` y con un pequeño solapamiento temporal para evitar perder cambios en el límite.
   Las ediciones de horario, categorías, públicos, lugar y organización hechas mediante los modelos
   de Django actualizan el cursor del evento. Cargas masivas con `QuerySet.update()` o SQL directo
   deben tocar `Event.updated_at` de los eventos afectados.
4. La importación es idempotente por `radar_event_id`; no usa título, slug ni URL como identidad.
5. Una cancelación o reprogramación actualiza la ficha; Radar gestiona recordatorios privados con consentimiento y dispositivos propios; Luna muestra el estado recibido.
6. Si un evento antes conocido deja de estar disponible, Luna lo retira de descubrimiento y conserva sólo la caché mínima necesaria para continuidad. Las relaciones privadas siguen siendo autoridad de Radar.
7. `updated_since` no comunica retiradas porque filtra eventos todavía públicos. Antes del corte hace falta un registro de cambios con retiradas explícitas y reconciliación, descrito en [el inventario de brechas](radar-api-central-gap.md).

## Mapeo mínimo

| Radar | Luna |
|---|---|
| `id` | `radar_event_id` |
| `title`, `summary`, `description` | contenido de la ficha consumida |
| `starts_at`, `ends_at`, `schedule`, `time_zone` | instantes, actividades y zona IANA del evento cuando está verificada |
| `event_status`, `attendance_mode` | estado y modalidad |
| `place`, `online_url` | ubicación pública |
| `organizer`, `publisher`, `contribution_role` | organizador real, organización publicadora verificada y atribución |
| `event_kind`, `parent`, `work`, `performers` | agrupación, funciones y contenido artístico público |
| `categories`, `audiences` | descubrimiento y preferencias |
| `admission_type`, `admission_options` | acceso y costos |
| `source_url`, `description_license`, `license_url` | procedencia y licencia pública cuando exista; `license_url` es `null` si sólo hay un permiso registrado |
| `schema_url`, `rdf_url`, `calendar_url` | interoperabilidad y exportación |
| `updated_at` | cursor de sincronización |

## Activación segura

La integración no se activa hasta que la API de Radar esté desplegada, tenga publicaciones reales aprobadas y pase pruebas de contrato, permisos, rendimiento y retirada. El cambio se hace detrás de una bandera en Luna: primero lectura paralela y comparación, después un grupo limitado y finalmente el corte. La bandera permite volver temporalmente al origen anterior durante la migración sin modificar ni borrar los datos canónicos de Radar.

Luna debe aplicar timeout, reintento con retroceso y caché de última respuesta válida. Un fallo de Radar no puede convertir borradores en contenido público ni provocar la eliminación masiva de eventos; las retiradas se confirman individualmente o mediante una ventana de reconciliación.


## Contrato de preferencias y descubrimiento (#19)

Radar conserva preferencias culturales explícitas y privadas: categorías, lugares,
modalidades e idiomas. No se infieren del historial ni se trasladan a Luna. La API
propia permite consultarlas/exportarlas, corregirlas, desactivarlas o borrarlas;
la autenticación compartida con clientes externos sigue pendiente. No se recopila
ubicación automática ni horarios/radio en esta fase. El feed anónimo es aleatorio;
una cuenta sin gustos vuelve a esa mezcla. Los snapshots duran 15 minutos y no
constituyen perfiles persistentes de visitantes. La API privada usa sesión y CSRF,
no-store y aislamiento por persona. La cronología y los filtros explícitos permanecen
separados del feed, que reserva exploración y limita concentración por organización
para reducir la burbuja de preferencias. El alcance y límites exactos preceden al
código en OpenAPI 0.4. No habilitar cuentas de producción antes de resolver los datos
legales pendientes de #12.


## Integraciones y propuestas nativas (#21 y #22)

Decisiones y contratos previos al código: `backend/apps/integrations/CONTRACT.md`,
`backend/apps/proposals/CONTRACT.md` y OpenAPI 0.5. Radar conserva la autoridad de los eventos
canónicos y de las propuestas nativas. Una issue de GitHub sigue siendo autoridad de su propio
contenido; un enlace editorial no crea una sincronización ni publica automáticamente.

Las conexiones pertenecen a una organización verificada y sólo las administra su equipo con
permiso suficiente. Las sesiones de navegador conservan CSRF. Los clientes servidor a servidor
usan credenciales opacas con ámbitos mínimos, caducidad, rotación y revocación; no reciben la
sesión personal, y el navegador no conserva secretos en localStorage, HTML público o VITE_*.
La propiedad del dominio se demuestra mediante TXT DNS consultado a un proveedor fijo; Radar
no descarga el sitio ni sigue sus redirecciones. El panel sólo declara estados observados.

Las propuestas externas tienen ID/revisión del origen, hash e idempotencia. Crear, cambiar o
retirar contenido requiere revisión editorial; el cliente no adquiere permiso para publicar.
Un feed acotado y durable de cambios/retiradas se limita a los vínculos de su propia integración.
No constituye identidad compartida de personas ni migra datos o credenciales de Luna.

Las propuestas y sugerencias nativas requieren una persona autenticada, permisos por objeto,
texto plano, límites, deduplicación, consentimiento al enviar y moderación antes de lectura
pública. Las retiradas desaparecen del catálogo público sin exponer autoría privada, correos,
consentimiento ni auditoría. El canal de vulnerabilidades sigue siendo SECURITY.md. Se documenta
conservación de borradores y retiradas en el contrato; la purga es explícita, sin timer nuevo.

Las migraciones nuevas son aditivas y deben probarse desde vacío y sobre una copia con filas
existentes. El propietario autorizó aplicarlas sólo después de verificar conservación de datos.
La recepción pública sigue cerrada por defecto con SITE_INTEGRATIONS_ENABLED y
COMMUNITY_PROPOSALS_ENABLED hasta resolver los datos legales reales. Esto no sustituye la
implementación ni sus pruebas con capacidades activas en una base aislada. Los estados de
capabilities permiten a Vue mostrar disponibilidad real y conservar la continuación GitHub.

## Recopilación editorial CoAfina y fuente Luna (#23–#24)

El propietario autorizó el 29 de noviembre de 2026 preparar a Luna como fuente del catálogo
cultural público. Esta excepción de alcance no incluye cuentas, secretos, preferencias,
asistencia ni suscripciones. Radar sigue siendo autoridad del catálogo revisado y del estado
personal de sus clientes. El despliegue de los cambios de Luna lo realizará el propietario.

La decisión de [recopilación](harvesting.md) es CLI y Admin privados, con archivos locales
acotados, propuestas, derechos por campo y revisión humana. La lectura remota autorizada se limita a dos endpoints fijos de Luna mediante
`sync_luna_export`; no se descargan contextos o destinos arbitrarios del documento. `HARVESTING_ENABLED=False` por defecto;
su activación para una carga editorial de test es independiente del registro público.

Sólo personal con permisos explícitos configura fuentes, prepara revisiones y decide su
aplicación. Los nuevos modelos son aditivos; la entrada no publica ni reemplaza automáticamente
un evento y nunca deduce una retirada de una página ausente. Payloads y auditoría son privados;
la salida usa el catálogo público existente. Los actores pueden anonimizarse al borrar su cuenta;
no se exporta su identidad. La conservación y limpieza explícita se describen en harvesting.md.

## Carga real de test observada

El 29 de noviembre se importaron y revisaron siete eventos reales de Luna en test,
con cuatro horarios internos en una temporada. Se conservaron identificadores y fechas,
sin copiar datos personales; posteriormente se verificaron seis imágenes CC0 y se prepararon como WebP. El lote público legacy aportó los hechos CC0;
el nuevo v1 respondió vacío. Véanse [resultado y límites](test-release-2026-11-29.md).

## Registro con documentos vigentes (#39)

El registro requiere sesión de navegador con CSRF, aceptación afirmativa de términos,
acuse del aviso y las dos versiones entregadas por capabilities. Se conservan versión y
fecha de cada documento, sin marcar aceptaciones de cuentas anteriores. Una versión
obsoleta se rechaza. En modo de despliegue, los flags no abren el registro ni el perfil
difusor si faltan datos del responsable. El nombre, domicilio y contacto se inyectan en
variables privadas de operación; no se incluyen domicilios particulares en Git.
La persona puede activar difusión y enviar borradores propios a revisión; no publica
ni verifica identidades Wikidata. No hay inicio de sesión compartido con Luna.

## Operación actual de la conexión TEST

La organización Luna ya tiene una cuenta administradora propia y siete enlaces de
publicadora. No se copiaron personas de Luna ni se sustituyó al organizador real de
los eventos. El acceso se conserva en un archivo privado del propietario, fuera de Git.
`radar-community-luna-sync-test.timer` lee cada quince minutos los recibos públicos y
prepara revisión editorial; actualmente snapshot_revision=0 y cero recibos aprobados.
La nueva sección y navbar `/radar/` están en el PR #2 de Luna, integrado en su main.
El propietario debe actualizar ese despliegue y autorizar registros para su exportación.

Antes de otra migración o gate de filas, detener sólo ese timer y esperar su servicio
inactivo; reactivarlo después. Las revisiones no se publican sin decisión editorial.
No se han abierto integraciones de escritura de sitios ni sesiones compartidas.

## Estado personal y notificaciones (#56)

Los nuevos guardados/recordatorios de Radar pertenecen a la sesión personal de Radar.
Luna continúa consumiendo catálogo público; no accede a favoritos, suscripciones push ni
claves VAPID, y no se importan sus cuentas o notificaciones. La identidad compartida entre
clientes sigue pendiente. Sólo los datos culturales revisados se reproducen en TEST.

## Enlaces y transporte de invitaciones (#78)

[Decisión y operación](invitation-mail.md): Radar conserva membresías e invitaciones.
El enlace privado se acepta explícitamente con sesión y CSRF; el modo manual sigue
disponible. La cola cifrada de Resend es opcional y permanece apagada hasta verificar
dominio, credencial y recepción. No verifica el correo de las cuentas ni implementa
recuperación de contraseña, identidad compartida o traslado de cuentas desde Luna.

## Verificación y recuperación de cuenta (#80)

[Decisión y contrato](account-security.md): Radar conserva las pruebas de control,
recuperación y sesiones. Los enlaces sólo se confirman explícitamente; no verifican
cuentas heredadas por inferencia ni comparten identidad con Luna. El módulo permanece
desactivado hasta verificar operación y entrega reales; no cambia la autoridad del catálogo.


## Perfiles públicos de organización (#85)

[Decisión y contrato](organization-agenda.md): directorio y perfil verificables, agenda
paginada con papeles organizador/publicador separados y JSON-LD con identidad estable.
Luna y otros clientes sólo consumen estas lecturas públicas; no reciben contactos,
membresías, identidad personal o permisos. No sustituye la reclamación editorial ni
activa integraciones privadas. Retirar verificación oculta todos los recursos del perfil.


## Alta y acceso inicial a organizaciones (#88)

[Decisión y privacidad](organization-requests.md): solicitudes personales privadas con
sesión/CSRF, revisión humana y acceso inicial sin ancla heredada o membresías previas.
Luna consume catálogo público; no recibe solicitudes, notas, cuentas o permisos. La
aprobación no publica eventos ni comparte identidad con clientes externos. Se mantienen
separados correo, representación institucional y permisos editoriales.
