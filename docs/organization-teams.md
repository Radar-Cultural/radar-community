# Equipos, cuentas y atribución (#12 y #18)

Contrato y decisiones previas a implementar membresías.

| Sujeto | Permisos |
| --- | --- |
| Visitante | Lecturas públicas paginadas; descubrimiento aleatorio |
| Persona con cuenta | Sesión propia y preferencias privadas |
| Difusor | Borradores personales y envío a revisión; fuente y responsable reales |
| Miembro editor de organización | Borradores de la organización verificada, edición mientras son borradores y envío a revisión |
| Administrador de organización | Lo anterior e invitaciones, roles, revocaciones y transferencia; sin permisos editoriales de Radar |
| Equipo editorial de Radar | Verificación de organización, revisión, publicación, corrección y retirada con permisos Django específicos |

Una persona puede pertenecer a varias organizaciones y mantener borradores personales.
La cuenta personal es la identidad para colaborar: no se comparten contraseñas. La
relación `OrganizationProfile.user` se conserva como ancla opcional de las cuentas
organizacionales heredadas, sin copiar credenciales ni datos desde Luna. Se crean
membresías administrativas para esas anclas en la migración. Una organización nueva
puede crearse en Admin sin crear una cuenta organizacional compartida.

`Event.created_by` es atribución interna de la persona que creó la ficha.
`Event.publisher` identifica la organización representada que publica la información.
`Event.organizer`/`external_organizer_name` identifican al organizador real de la actividad,
y `source_url` señala la fuente original. Son responsabilidades distintas. Compartir
una fuente pública no reclama la identidad ni los eventos del organizador.
La API pública muestra sólo identidad pública de la publicadora verificada, el organizador,
el tipo de aportación y su fuente; nunca contactos, membresías ni auditoría.

La invitación contiene email destinatario, rol y caducidad de siete días. El secreto se
guarda como hash; el token se devuelve una sola vez a quien invita para entrega manual.
El transporte opcional se define en [#78](invitation-mail.md); sin configuración se comparte
un enlace privado manualmente. Aceptar exige sesión de una cuenta personal con
ese correo y una organización aún verificada. Una invitación consumida, caducada o
revocada no permite acceso. La aceptación, las revocaciones y los cambios de rol se auditan.

La gestión toma un bloqueo de la organización en la transacción. No se puede revocar
ni degradar al último administrador activo; para transferir, promover primero al nuevo
responsable y después salir. La pérdida de verificación impide nuevas aportaciones e
invitaciones del equipo. No retira por sí sola eventos ya aprobados: eso requiere una
decisión editorial explícita. Las membresías nunca conceden permisos de publicación.

Los permisos de borradores comprueban membresía activa, organización y estado en cada
escritura. El autor de un borrador de organización tampoco conserva acceso tras revocación
por el mero hecho de estar en `created_by`. El envío bloquea edición hasta devolución
editorial; guarda aceptación de exactitud y derechos, versiones y decisión de envío.
El catálogo público sigue siendo de sólo lectura y usa `Event.objects.public()`.

El registro y las contribuciones públicas permanecen desactivados en producción hasta
definir la entidad responsable, contacto y textos legales definitivos. El aviso debe
explicar membresías, invitaciones, auditoría, preferencias, exportación/corrección/borrado
y vías de retirada. No publicar emails o auditoría mediante endpoints de catálogo.


## Descartar borradores

`DELETE /me/events/{id}/` exige los mismos permisos de cuenta/equipo activos que la edición,
sesión y CSRF. Sólo permite descartar borradores; revisión y publicaciones requieren actuación
editorial. El descarte cambia a `archived`, registra actor y transición, y deja de devolver la
contribución en la API privada; conserva filas e historial. Primero deben descartarse las
funciones activas de una agrupación. No hay eliminación definitiva desde esta API.
