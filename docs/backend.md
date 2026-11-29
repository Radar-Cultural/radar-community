# Backend

## Objetivo

El backend inicia la base de datos cultural canónica de Radar Community con Django REST Framework. Toma como referencia conceptos probados en Luna —catálogos, lugares normalizados, fuentes, licencias, publicación y moderación— sin copiar su dominio académico, personalización de tarjetas ni credenciales de integraciones personales.

## Aplicaciones

| App | Responsabilidad |
|---|---|
| `accounts` | Usuario UUID, preferencias privadas, organizaciones, membresías e invitaciones auditadas. |
| `catalog` | Catálogos y lugares, correspondencias externas y revisión de identidades Wikidata. |
| `events` | Funciones, series, festivales, obras, artistas, historial y aceptación de publicación. |
| `moderation` | Reportes y decisiones auditables. |
| `api` | Catálogo público, descubrimiento, widgets, sesión y aportaciones privadas con equipos. |

## Frontera pública

El catálogo público de la API `v1` sólo permite `GET`, `HEAD` y `OPTIONS`. La API privada permite
registro y sesión del mismo origen, activación voluntaria del perfil difusor y borradores propios
que se envían a revisión. Ningún difusor puede publicar directamente: la revisión y publicación
siguen en Django Admin. Registro y contribuciones están desactivados por defecto con `DEBUG=False`
hasta publicar aviso integral y términos definitivos. El contrato y los permisos se detallan en
[interacciones de Community](community-interactions.md).

La consulta pública usa exclusivamente `Event.objects.public()`. No expone borradores, contenido oculto, contenido retirado, autores internos ni decisiones de moderación.

La API también entrega sincronización incremental por `updated_since`, orden estable, agenda interna, opciones de admisión, vínculos verificables e imagen únicamente cuando existe una licencia reutilizable. JSON-LD, RDF/XML e iCalendar se generan desde la misma publicación pública para evitar divergencias.
La ficha HTML de Django presenta el programa, públicos, enlaces, ubicación con país y opciones de
entrada con precio y moneda cuando están publicados. Muestra la hora en la zona local del visitante
y la zona IANA del evento como referencia. Si hay coordenadas, ofrece un mapa bajo demanda. La
interfaz de navegación permanece en español.

La moderación se aplica mediante una operación transaccional: exige el permiso `review_content_reports`, bloquea el reporte y el evento mientras cambia su estado, asigna responsable y conserva visibilidad anterior, visibilidad nueva, motivo y marca temporal. Las decisiones guardadas son inmutables desde Django Admin.

En Django Admin, `created_by` se fija a la persona autenticada al crear un evento y `published_by` a quien lo publica. Ambos campos y `visibility_status` son de sólo lectura; las acciones de visibilidad pasan por moderación. Editar o despublicar un evento ya publicado exige `publish_event`. El estado, la asignación y la autoría de un reporte tampoco se modifican desde su formulario: las transiciones se registran mediante decisiones de moderación.

Los eventos se crean como borradores y avanzan por `draft → in_review → published`. Un borrador autorizado puede descartarse mediante archivo lógico; no se borran filas ni auditoría. Desde revisión se puede devolver a borrador; una publicación puede volver a revisión o archivarse; un archivo puede regresar a borrador. Enviar un borrador a revisión no requiere un permiso editorial extra, devolverlo desde revisión requiere `review_event` y publicar, editar o retirar una publicación requiere `publish_event`. Cada cambio de estado administrativo guarda actor, estado anterior, estado nuevo y fecha en `EventPublicationDecision`. La bitácora es de sólo lectura en Admin y no se permite borrar eventos desde esa interfaz.

La verificación y revocación de organizaciones exigen el permiso `verify_organization`, además del acceso administrativo normal. El actor y la fecha de verificación se fijan desde la sesión y son de sólo lectura; la cuenta propietaria de una organización no puede sustituirse al editarla.

## Autenticación

- Admin y operaciones privadas del navegador: sesión segura y CSRF, incluso en registro y acceso.
- API pública: lectura anónima con throttling y paginación.
- OAuth/OIDC o credenciales para integraciones se decidirán mediante ADR/issue antes de exponer escrituras.
- No se usa Basic Auth ni se entregan tokens permanentes al frontend.

## Base de datos

SQLite se permite para desarrollo y CI. Producción exige PostgreSQL mediante `DATABASE_URL`. Las ubicaciones usan identidad estable, jerarquía y coordenadas; el código de país es explícito y la clave de identidad incluye región y país para no mezclar recintos homónimos en distintos territorios. La normalización conserva escrituras no latinas y los slugs de categorías, públicos y organizaciones reciben un identificador ASCII estable cuando el nombre no puede transliterarse. Los alias de búsqueda pueden repetirse entre recintos, pero no dentro de uno mismo. Los eventos conservan fuente verificable, estado Schema.org y estado interno de publicación por separado.

## Seguridad

- `DEBUG=False` y secretos obligatorios en producción.
- Hosts y orígenes CSRF explícitos.
- HTTPS, cookies seguras, HSTS, `X-Frame-Options` y `nosniff`.
- Sin CORS comodín; desarrollo usa proxy de Vite.
- JSON por defecto y renderer navegable HTML explícito; widgets HTML en ruta separada.
- Las representaciones semánticas e iCalendar usan vistas explícitas y de sólo lectura; no amplían los renderers globales de DRF.
- Límite de 100 resultados por página y consultas textuales de hasta 120 caracteres.
- Los filtros temporales requieren zona horaria explícita para no interpretar fechas internacionales como hora de México.
- Nginx/Cloudflare deben aplicar límites adicionales; el throttling de DRF no es protección DDoS.

## Contratos y operación de esta actualización

- [Eventos complejos y LOD](architecture-events.md): modelo, fuentes, JSON-LD, conciliación y preferencias.
- [Equipos y atribución](organization-teams.md): roles, permisos por objeto, migración y privacidad.
- [Widgets](widgets-backend.md): lectura incrustable sin escrituras ni autenticación.
- [Dos dominios bajo /backend](backend-domains.md): entornos independientes y tareas manuales.

Las nuevas migraciones agregan tablas y campos conservando UUID y valores heredados.
Los QID existentes pasan a candidatos privados; requieren revisión antes de exportarse.
Las membresías del ancla heredada se inicializan como administradoras; la organización
puede existir sin esa cuenta compartida. La atribución de eventos ajenos no se reclama.
Antes de migrar otra instancia, respaldar y revisar posibles nombres/correos que sólo
difieran por mayúsculas: la nueva unicidad rechaza esas colisiones y nunca elimina cuentas.

Los cambios de obra, artista, organización publicadora o correspondencia externa actualizan
el cursor de eventos afectados. El SQL directo elude esas señales; debe tocar `updated_at`.
El cursor incremental sigue sin sustituir una reconciliación de retiradas.


## Comprobación por capacidad

[backend-acceptance.md](backend-acceptance.md) relaciona las issues, archivos y pruebas de esta
actualización. Las pruebas de bloqueo usan `TransactionTestCase` en PostgreSQL real: SQLite no
prueba `select_for_update`. La suite también cubre la selección de `.env` por instancia. Las
cuentas, invitaciones y gustos siguen fuera del catálogo público y del diagrama de datos.

Las dependencias de validación de YAML/JSON Schema están fijadas sólo en `requirements-dev.txt`; las dependencias de producción no cambian. `api/test_contract.py` compara respuestas reales contra OpenAPI3.1 para prevenir divergencias de tipos, nulos y campos públicos.
