# Arquitectura

## Visión general

```text
Navegador
  ├─ /, /agenda/      → Nginx → build Vue
  ├─ /backend/api/v1/ → Nginx → Gunicorn → Django REST Framework → PostgreSQL
  ├─ /backend/eventos/<slug>/ → Nginx → Django → ficha HTML indexable
  └─ /backend/admin/  → Nginx → Django Admin, sesión y CSRF

Internet → Cloudflare → túnel dedicado → Nginx local
```

El frontend y la API comparten origen público. En desarrollo, Vite usa un proxy local para `/api`; no se habilita CORS comodín. Radar Cultural conserva el catálogo canónico y las preferencias, guardados, recordatorios y notificaciones privados ya implementados. Asistencia, identidad compartida y acceso personal desde clientes externos siguen pendientes de arquitectura. Luna y otras agendas consumirán estas funciones mediante identidad y permisos definidos, usando el UUID estable de Radar en lugar de duplicar la ficha cultural. Consulta [las brechas frente a Luna](radar-api-central-gap.md).

## Frontend

Vue compone portada, agenda y páginas informativas con tema claro/oscuro, movimiento reducido,
componentes semánticos y recursos optimizados por Vite. Portada y agenda consumen la misma API
pública de Radar mediante rutas relativas `/api/v1/` en local y `/backend/api/v1/` en los dos dominios públicos; Vite usa un proxy local hacia Django y
Nginx conserva ese mismo origen en las instancias desplegadas. Los enlaces de eventos conducen a la
ficha HTML servida por Django. El frontend no contiene secretos ni simula llamadas a servicios
inexistentes.

## Backend

Django conserva por separado:

- estado cultural de un evento (`EventScheduled`, cancelado, pospuesto o reprogramado);
- estado editorial (`draft`, revisión, publicado o archivado);
- visibilidad de moderación (público, oculto o retirado).

Esta separación evita publicar un borrador o confundir cancelación con retirada. Los eventos públicos requieren fuente verificable y sólo salen de `Event.objects.public()`.

Los catálogos normalizan lugares y alias con identidad estable. Organización, evento y lugar tienen UUID; los slugs son rutas legibles, no identificadores internos.

## Contrato

`backend/openapi.yaml` es la fuente autoritativa. La implementación, las pruebas y la colección Postman deben derivarse o contrastarse contra ese archivo. Los cambios incompatibles requieren versión nueva.

Cada evento publicado ofrece tres representaciones complementarias: JSON de la API para aplicaciones, JSON-LD/RDF/XML con vocabulario Schema.org para interoperabilidad y un archivo iCalendar para exportación. Todas nacen del mismo evento filtrado por `Event.objects.public()`.

## Capacidades y límites actuales

- El catálogo anónimo es de lectura y paginado. Las personas y equipos gestionan borradores
  privados con sesión y CSRF; Django Admin conserva publicación y moderación.
- Preferencias, guardados, recordatorios y notificaciones pertenecen a Radar. Las personas
  controlan consentimiento, dispositivos y revocación. No se comparten por copia con Luna.
- Organizaciones tienen perfiles públicos, membresías e invitaciones, y solicitudes privadas
  de alta/acceso inicial con revisión humana. La pertenencia no concede permisos editoriales.
- Verificación y recuperación por correo están implementadas detrás de flags, pero el transporte
  real permanece pendiente; no se promete envío por disponer del código.
- Las integraciones de sitios y propuestas nativas conservan sus flags separados. Los registros
  de cambios/retiradas disponibles para integraciones autorizadas no constituyen una API pública
  global ni autenticación compartida de personas.
- Siguen pendientes asistencia, conexiones de calendario, OAuth/identidad entre clientes y
  el piloto institucional. No se implementan venta de entradas ni analítica de personas.
- El backend ya opera con PostgreSQL, Gunicorn, Nginx y Cloudflare. Versión activa, pruebas,
  migraciones y alcance se observan en [estado operativo](production-runtime.md), por separado
  de lo que puede estar preparado únicamente en código.

## Preparación de dos instancias

`DJANGO_ENV_FILE` selecciona un archivo privado por proceso; `DJANGO_STATIC_ROOT`, cookies,
claves y PostgreSQL separan producción y pruebas incluso al reutilizar el mismo código.
Las rutas, comandos y límites de la verificación local están en [backend-domains.md](backend-domains.md).
El inventario por issue está en [backend-acceptance.md](backend-acceptance.md).
