# Radar como API central: brechas frente a Luna

Este documento separa las funciones comprobables en el código local de Radar Community de las
que faltan para que Luna y las próximas agendas consuman a Radar como motor principal. Combina el
inventario de arquitectura con capacidades implementadas; el [estado operativo](production-runtime.md)
identifica qué versión está desplegada.

## Decisión de autoridad

Radar Cultural será la fuente canónica de categorías, públicos, lugares, organizaciones, eventos,
horarios, licencias y estado editorial. También será la fuente principal de preferencias
culturales, favoritos, asistencia, recordatorios y notificaciones por persona. Luna y las futuras
agendas presentarán esas funciones como clientes. La personalización visual de tarjetas y los
datos académicos propios de Luna permanecen allí.

La lectura anónima del catálogo sigue siendo de sólo lectura. Las futuras operaciones privadas
requieren autenticación y autorización diferenciadas. No se copian cuentas, credenciales, tokens
OAuth, suscripciones push ni historiales personales desde Luna por traslado de base de datos.
Cualquier migración de personas necesita consentimiento, mapeo de identidad y procedimientos
de corrección y retirada.

## Estado actual

La navegación opcional institucional (#127) añade `institutional_enabled` a las
capacidades de la instancia, sin exponer membresías o instalaciones personales.
Mi cuenta enlaza al módulo Django habilitado; la extensión vuelve a comprobar correo
verificado y permisos canónicos. No hay copia de identidad, catálogo ni cuenta nueva
por agenda. La disponibilidad del enlace no acredita contratación o acceso individual.
Véase [acceso a agendas institucionales](institutional-navigation.md).

- **Radar implementado:** modelos UUID de usuarios, organizaciones, eventos, catálogos y moderación;
  publicación y revisión mediante Django Admin; API DRF pública paginada para eventos y
  catálogos; filtro geográfico, ficha HTML, Schema.org JSON-LD/RDF/XML e iCalendar. Sesiones de
  navegador, preferencias privadas, guardados, recordatorios, notificaciones, descubrimiento y
  borradores personales/de equipo están implementados. Las organizaciones tienen perfiles,
  membresías, invitaciones y solicitudes privadas revisadas. Vue consume la API en desarrollo
  y en las dos instancias; flags y verificación operativa se distinguen en el estado de producción.
- **Radar pendiente:** identidad compartida y autenticación para datos personales desde clientes externos;
  asistencia, reportes y conexiones de calendario. Las integraciones autorizadas tienen su
  registro acotado de cambios/retiradas; no es una API pública global de sincronización. La decisión
  para cuentas de navegador, borradores, mapa y widgets se registra en
  [interacciones de Community](community-interactions.md); su implementación se comprueba por separado.
- **Operación:** el backend está desplegado en ambos dominios; la entrega actual se activó en producción y TEST ([estado](production-runtime.md)). Los tres eventos DEMO se generan sólo en
  SQLite con `DEBUG=True`; no son programación real ni datos para sincronizar con Luna.

## Inventario de paridad

| Capacidad existente en Luna | Radar hoy | Resultado necesario en Radar |
|---|---|---|
| Eventos, actividades, categorías, públicos, lugares, organizadores, licencias y Schema.org | Modelos, Admin y lectura pública | Operar con publicaciones reales aprobadas y pruebas de contrato. |
| Cuentas y perfil de gustos | Sesión y gustos explícitos privados; registro configurable por instancia, activo con aviso vigente | Identidad entre agendas, consentimiento definitivo y gestión integral de cuenta. Los estilos de tarjeta quedan fuera. |
| Descubrimiento por intereses y exploración general | Agenda, proximidad y feed estable de 15 minutos: aleatorio anónimo o por gustos explícitos | Integrar feed/preferencias en clientes autorizados y comprobar diversidad en operación; sin métricas personales. |
| Eventos guardados (`EventBookmark`) | Modelo y API privada paginada, sesión/CSRF | Implementado en Radar; integración privada de clientes externos pendiente. |
| Asistencia (`EventAttendance`) | Sin modelo ni endpoint | Estado privado por persona y evento, transiciones válidas y reglas para eventos retirados o pasados. |
| Recordatorios | Guardados con anticipación, ledger y entregas por dispositivo | Implementado en Radar con actualización por fecha/estado; identidad entre clientes pendiente. |
| Notificaciones (`Notification`) | Bandeja privada paginada y borrado | Implementada; no se ofrece estado de lectura compartido entre clientes. |
| Push y Google Calendar | Web Push con consentimiento, revocación y worker por instancia | Push implementado; Google Calendar pendiente. |
| Creación, colaboración y reportes | Borradores personales/de equipo, membresías, invitaciones, solicitudes revisadas y auditoría; publicación y moderación en Admin | Reportes por API, correcciones de publicaciones e integración privada de clientes; piloto humano y entrega real de correo. |
| Consumo desde otras agendas | `updated_since` sobre eventos públicos; integraciones autorizadas con cursor/retiradas acotadas | Validar consumidores reales y reconciliación; no equiparar ese acceso autorizado con un feed público global. |

El inventario no obliga a publicar todo en una versión. Push y Google Calendar tienen más
dependencias de privacidad y operación que el estado personal básico. Tickets, datos académicos
y presentación visual de Luna no son parte automática del motor cultural común.

## Orden de implementación y criterios de cierre

1. **Contrato e identidad.** Registrar en issue/ADR un sujeto de usuario estable, vínculo de
   cuentas de Luna, autenticación de navegador y servidor a servidor, alcance por cliente,
   revocación, consentimiento y política de datos. Diseñar la API privada en
   `backend/openapi.yaml` antes del código. Probar aislamiento entre personas y clientes.
2. **Estado personal esencial.** Completar favoritos, asistencia y recordatorios sobre las preferencias privadas ya implementadas con
   migraciones, unicidad, permisos por objeto, operaciones idempotentes y respuestas privadas
   sin caché compartida. Añadir bandeja y entrega de notificaciones con reintentos acotados y
   deduplicación. Probar CSRF con sesiones, abuso, borrado, corrección y revocación.
3. **Contribución cultural.** Permitir borradores autenticados y cambios revisados sin
   publicación directa. Conservar revisión editorial, atribución, licencias, reportes y retirada.
   Ninguna agenda obtiene permiso implícito para modificar eventos de terceros.
4. **Sincronización de consumidores.** `updated_since` sólo devuelve eventos todavía públicos;
   no informa que uno fue ocultado, retirado o perdió una organización verificada. Añadir
   registro/cursor de cambios con retiradas explícitas y reconciliación probada. Conservar el
   UUID como identidad estable; no sincronizar por slug, título ni URL.
5. **Canales y descubrimiento.** Integrar en clientes la selección por intereses ya disponible en la API, sin ranking basado en vistas,
   guardados o asistencia. Incorporar correo, push o calendario externo sólo tras definir
   consentimiento, seguridad de credenciales, trabajos, observabilidad y bajas.
6. **Operación y corte.** Completar aviso de privacidad y términos con datos legales reales;
   desplegar con PostgreSQL, respaldo y servicio dedicado; publicar eventos aprobados; verificar
   contrato, seguridad, rendimiento y retirada. Migrar Luna detrás de una bandera: lectura
   paralela, comparación, grupo limitado y corte gradual con rollback documentado.

Cada bloque debe convertirse en issues enfocadas. No se considera terminado por tener un
modelo, un test local o un build: exige pruebas de contrato, permisos, integración de cliente y,
para el corte, evidencia del dominio público.


## Contrato de preferencias y descubrimiento (#19)

La ampliación de portada local (#66) se documenta en [home-discovery.md](home-discovery.md)
y OpenAPI: Puebla por defecto, ubicación elegida temporal y gustos dentro de cada zona.
No cambia la autoridad de preferencias ni añade identidad compartida con Luna.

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
acotados, propuestas, derechos por campo y revisión humana. No hay un recolector remoto activo,
ni se descargan URLs o contextos indicados por un archivo. `HARVESTING_ENABLED=False` por defecto;
su activación para una carga editorial de test es independiente del registro público.

Sólo personal con permisos explícitos configura fuentes, prepara revisiones y decide su
aplicación. Los nuevos modelos son aditivos; la entrada no publica ni reemplaza automáticamente
un evento y nunca deduce una retirada de una página ausente. Payloads y auditoría son privados;
la salida usa el catálogo público existente. Los actores pueden anonimizarse al borrar su cuenta;
no se exporta su identidad. La conservación y limpieza explícita se describen en harvesting.md.

## Registro con documentos vigentes (#39)

El registro requiere sesión de navegador con CSRF, aceptación afirmativa de términos,
acuse del aviso y las dos versiones entregadas por capabilities. Se conservan versión y
fecha de cada documento, sin marcar aceptaciones de cuentas anteriores. Una versión
obsoleta se rechaza. En modo de despliegue, los flags no abren el registro ni el perfil
difusor si faltan datos del responsable. El nombre, domicilio y contacto se inyectan en
variables privadas de operación; no se incluyen domicilios particulares en Git.
La persona puede activar difusión y enviar borradores propios a revisión; no publica
ni verifica identidades Wikidata. No hay inicio de sesión compartido con Luna.

## Favoritos y recordatorios de navegador (#56)

La nueva decisión y contrato viven en `backend/apps/notifications/CONTRACT.md` y OpenAPI.
Radar conserva favoritos y anticipación privados; ajustes globales, dispositivos consentidos
y bandeja propia, con sesión/CSRF y borrado/revocación. No incluye identidad compartida,
asistencia ni Google Calendar. Los endpoints push y sus claves son privados; VAPID distinto
por instancia. Ambos dominios están activos; la recepción real en TEST y los límites se registran en
[la evidencia de entrega](notifications-languages-release.md).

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
