# Invitaciones y correo transaccional (#78)

Decisión previa al código, 8 de diciembre de 2026. Radar mantiene la autoridad sobre
cuentas, membresías e invitaciones. Resend es solamente un transporte opcional; Luna no
recibe cuentas, secretos ni estados privados. No se instala un servidor SMTP compartido:
la comprobación en WACoding no pudo validar salida SMTP directa fiable.

## Contrato y privacidad

La invitación manual sigue funcionando. Su enlace apunta a `/cuenta/#invite=TOKEN` en el
origen configurado por el operador, nunca en un Host suministrado por el cliente. El
fragmento no se envía al servidor al navegar. La pantalla lo retira de la URL y conserva
el código sólo en memoria durante el acceso/registro. Aceptar es una acción explícita,
con sesión personal, CSRF, correo coincidente y las comprobaciones vigentes de rol,
verificación, caducidad y consumo único. Poseer el enlace no verifica el correo de la cuenta.

Sólo administradores del equipo consultan la lista paginada de invitaciones, incluidos
correo destinatario, rol, caducidad y estado de transporte. Nunca se devuelve el hash ni
el código anterior. La creación devuelve el código una vez para compartirlo privadamente.
Las lecturas, revocaciones y salida del equipo siguen disponibles si se pausan nuevas
contribuciones. No se puede retirar al último administrador ni publicar eventos mediante
una membresía.

`delivery=manual` es el valor por defecto. `email` exige configuración completa y flag
explícito; sin ellos responde 503 sin crear invitación. No existe un endpoint de correo
arbitrario. El proveedor sólo recibe remitente, un destinatario y el mensaje de invitación
con nombre de organización, rol, caducidad y enlace. No recibe contraseña, preferencias,
historial, suscripciones push ni el catálogo. Los textos del aviso explican esta finalidad.

El mensaje completo, incluido el enlace, se cifra con Fernet usando una clave propia fuera
de Git y distinta de DJANGO_SECRET_KEY. No se registra en logs ni se expone al Admin.
El payload se borra al aceptar el proveedor, cancelar o agotar reintentos. La invitación
y auditoría previas mantienen su conservación para gestionar accesos; no se duplican en
una segunda autoridad. No hay webhooks ni afirmación de llegada al buzón en este módulo.

## Cola y operación

Dos tablas nuevas: entregas (una por invitación) y presupuesto diario UTC por instancia.
No se alteran cuentas ni se rellenan verificaciones históricas. El worker obtiene una
concesión de 120 segundos bajo bloqueo, libera la transacción antes de HTTP y comprueba
concesión al finalizar. PostgreSQL usa skip_locked; SQLite sirve para pruebas secuenciales.
Revocación/aceptación cancela trabajo pendiente; se vuelve a comprobar vigencia antes de
enviar. Una revocación concurrente con HTTP puede dejar llegar un correo, pero su enlace
no permite aceptar una invitación revocada.

POST fijo a `https://api.resend.com/emails`, TLS, sin redirecciones, un destinatario,
timeout acotado y `Idempotency-Key` estable por entrega. Máximo seis intentos, retroceso
acotado y Retry-After numérico hasta una hora. Reclamaciones perdidas también reutilizan
la misma clave. Después de 23 horas desde el primer intento se detiene una entrega
incierta: no se promete deduplicación fuera de la ventana de 24 h del proveedor.
Se reserva presupuesto antes de cada intento (también si falla la red); límites privados
por instancia deben sumar menos que la cuota compartida del proveedor. Hay como máximo
100 mensajes pendientes por organización. El comando procesa como máximo 100 por ejecución.
`accepted` significa que Resend admitió el mensaje, no que llegó al buzón.

El envío está desactivado por defecto, también en DEBUG. Variables privadas:
`TRANSACTIONAL_EMAIL_ENABLED`, `RESEND_API_KEY`, `TRANSACTIONAL_EMAIL_FROM`,
`TRANSACTIONAL_EMAIL_KEY` (Fernet), `TRANSACTIONAL_EMAIL_DAILY_LIMIT` (1–100, defecto 10)
y `FRONTEND_ORIGIN` (HTTPS en producción, sin path/query/fragmento). Al cambiar de origen
o clave se deben drenar/cancelar las entregas previas; no cambiar su payload entre reintentos.
Las claves de descifrado antiguas pueden mantenerse temporalmente en
`TRANSACTIONAL_EMAIL_PREVIOUS_KEYS` para rotación, fuera de Git.

`manage.py deliver_transactional_mail --limit 20` exige configuración válida. No se crea
timer ni se activa el flag hasta verificar dominio/remitente, clave dedicada, cuota,
recepción real y manejo de fallos en TEST. El modo manual no depende del proveedor.
Verificación y recuperación están implementadas en [el módulo de cuenta](account-security.md),
con su propio flag todavía apagado hasta validar entrega real.

Fuentes primarias: [enviar mensajes](https://resend.com/docs/api-reference/emails/send-email),
[idempotencia](https://resend.com/docs/dashboard/emails/idempotency-keys).

`manage.py purge_invitation_mail --limit 100` elimina payloads de invitaciones
caducadas, aceptadas o revocadas sin necesitar proveedor, clave o envío habilitado.

## Evidencia de desarrollo

349 pruebas pasan en SQLite (11 omitidas) y PostgreSQL 18.7 (2 omitidas). La
migración se prueba desde cuentas, membresías e invitaciones heredadas y sólo crea
dos tablas. El SQL PostgreSQL se revisó sin eliminación o actualización de datos.
Frontend: instalación fijada, formato, lint, tipos, pruebas y build correctos.
Seis recorridos en Chromium (1440/768/390, claro/oscuro) comprueban enlace privado,
código retirado de URL, rechazo de otra cuenta, registro sin aceptación automática,
aceptación explícita y salida del editor, sin desbordes ni errores JS. El selector
de envío/cola/revocación se comprueba adicionalmente sobre configuración SIMULATED,
sin worker ni mensaje real. Informes en `docs/evidence/2026-12-08-invitation-mail/`.
La suite final ARM/PostgreSQL17 pasó 350 pruebas (dos omitidas), con CI verde de PR y main.
La migración y el código se activaron primero en TEST y después en producción,
con respaldo y sin cambios/eliminaciones de filas previas. Se conservaron 258 y 50 eventos.
Ambos dominios pasan seis revisiones públicas de cuenta; Resend permanece apagado.
[Estado operativo](production-runtime.md) y evidencia pública en la misma carpeta.
El código de verificación/recuperación se integró en PR83; la activación real de correo
sigue en #80 y no se da por terminada.

Al rotar la API key, mantener la misma cuenta de Resend; no cambiar de cuenta con
mensajes pendientes. Una clave de idempotencia no deduplica entre cuentas distintas.
