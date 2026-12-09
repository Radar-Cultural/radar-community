# Verificación de correo y recuperación (#80, implementación #82)

Decisión previa al código. Radar conserva cuentas, pruebas de control y sesiones; Resend
sólo transporta mensajes. No se trasladan identidades de Luna. El transporte de #78 se
reutiliza con presupuesto diario compartido, cifrado, concesiones de trabajo e idempotencia.

## Cuenta y pruebas de control

`email_verified` es privado y sólo cierto si hay fecha y prueba ligada al correo actual.
Las cuentas heredadas empiezan sin verificar, sin cambiar contraseñas, permisos o sesiones.
No se exige verificación retroactiva para conservar las funciones existentes. Una
invitación de organización no verifica el correo. El Admin no ofrece marcarlo manualmente.
Cambiar correo mediante `User.save` elimina la prueba previa e invalida desafíos y mensajes
pendientes; cambios SQL/bulk deben pasar por el mismo servicio de invalidación.

Los desafíos usan token aleatorio de 256 bits, hash SHA256, propósito separado, usuario,
huella del correo y de la credencial, caducidad y consumo/revocación. Verificar exige
sesión de la misma cuenta y CSRF; dura 24 horas. Recuperar contraseña dura 30 minutos y
no requiere sesión, pero sí CSRF y un token válido. Un cambio de correo/credencial o baja
invalida el enlace. GET no consume pruebas ni cambia cuentas. El token sólo viaja en el
fragmento `/cuenta/#verify=...` o `#reset=...`, retirado al abrir y mantenido en memoria.
Las solicitudes nunca devuelven el token, ni siquiera en DEBUG.

## Recuperación sin enumeración

La solicitud responde 202 con el mismo mensaje para cuentas existentes, desconocidas,
inactivas, sin contraseña utilizable o limitadas. Se hace trabajo de cola equivalente
para destinatarios existentes y desconocidos: desafío con usuario nulo en estos últimos,
mensaje cifrado y cancelación por el worker antes de cualquier envío o reserva de cuota.
No se envía correo a personas sin cuenta ni se activa posteriormente un desafío por
registrarse. No se promete tiempo constante de red o del motor de base de datos.

Límites: tres solicitudes por destinatario en cada ventana horaria UTC y mil por instancia/día, bajo bloqueo
en BD. Las claves son HMAC, sin correo en caché o URL. Scopes por IP/sesión y límites
Nginx/Cloudflare complementan esos presupuestos. Pedir otro enlace no invalida uno anterior
todavía vigente ni cambia contraseña, sesiones o dispositivos. Al confirmar, se exige
contraseña dos veces, validadores Django y consumo único bajo bloqueo de usuario y desafío.

La contraseña se guarda con `set_password`. No se inicia sesión automáticamente ni se
mantiene la sesión antigua con `update_session_auth_hash`: las sesiones de esa cuenta
dejan de autenticar por el cambio de hash. Se pausan notificaciones y se eliminan sus
suscripciones push y entregas pendientes; favoritos, gustos, contenido, membresías y
credenciales organizativas permanecen. Una entrega ya en tránsito no puede retirarse.
Se prepara un aviso de cambio sin contraseñas. Confirmar un enlace ya entregado no depende
de una llamada síncrona al proveedor; si falta configuración para el aviso, se registra
como no preparado, sin revertir la contraseña. La recuperación no verifica por sí sola
el correo ni sustituye atención humana ante una cuenta comprometida.

## Cola, conservación y activación

Una base abstracta comparte campos de entrega sin alterar la tabla de invitaciones.
Las entregas de cuenta distinguen enlace y aviso de cambio; tienen claves de idempotencia
propias e inmutables. El worker revalida propósito, cuenta, correo y caducidad, consume
el mismo presupuesto diario de #78 y no mantiene bloqueos durante HTTP. La admisión del
proveedor no acredita recepción. Los mensajes son ES/EN/FR/PT según idioma solicitado.

Los avisos de cambio vencen a las 24 horas del cambio. Se conservan desafíos/metadatos hasta siete días; los payloads se vacían al resolver,
cancelar o caducar, y las cuotas expiran a las 48 horas. Una purga explícita y acotada
funciona con el transporte apagado. Desafíos, destinatarios, hashes, contraseñas y mensajes
no se registran en Admin, logs, API pública o analítica. Las claves de cifrado son privadas.

`ACCOUNT_SECURITY_ENABLED=False` por defecto. Se requieren ese flag y transporte listo
para solicitar correo; las confirmaciones sólo dependen del flag, sesión cuando procede,
CSRF y prueba válida. Así, pausar nuevas inscripciones no impide recuperar una cuenta.
En ambos dominios el flag permanece apagado hasta verificar cuenta/dominio/remitente de
Resend, credencial dedicada, cuota, texto del aviso y recepción real en TEST. No se crea
un timer ni se declara entrega real por una prueba con proveedor simulado.

La migración agrega dos campos de verificación y tablas nuevas; no rellena pruebas falsas,
cambia AUTH_USER_MODEL ni elimina datos. Debe pasar conservación de filas heredadas,
concurrencia PostgreSQL, CSRF, reutilización, otra cuenta, cambio de correo/contraseña,
revocación de sesiones/dispositivos y seis tamaños/temas antes de activar el código.

Fuentes: [OWASP recuperación](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
y [sesiones Django](https://docs.djangoproject.com/en/5.2/topics/auth/default/#session-invalidation-on-password-change).

## Evidencia local antes de integrar

374 pruebas pasan en SQLite (13 omisiones) y PostgreSQL18.7 (dos omisiones); la
migración conserva credenciales, membresía y cola heredadas, sin verificar correos
por inferencia. Instalación fijada, formato, lint, tipos, pruebas Node y build pasan.
Seis recorridos Chromium verifican solicitud → enlace → confirmación explícita →
recuperación → rechazo de sesión antigua → entrada con contraseña nueva. El cambio de
cuenta conserva el enlace, y las contraseñas distintas se rechazan antes de enviar.
Ocho recorridos adicionales comprueban ES/EN/FR/PT, foco y teclado; dos comprueban
flags realmente apagados y login existente sin escrituras de seguridad. Sin desbordes
ni errores JS. El buzón se simuló externamente al código de la aplicación, en SQLite
aislada y cuentas FICTICIAS, con sólo tres eventos seed_demo_events. No hubo correo real.
Informes en `docs/evidence/2026-12-08-account-security/`; CI, ARM y despliegue se
reportan por separado y no se consideran probados por un build local.


## Despliegue verificado y pendiente externo

PR83 integrado a mainfd15c31 con CI verde de PR y main. Candidato inmutable348archivos,
374pruebas ARM/PostgreSQL17 correctas. `accounts0009` revisada como tres CreateModel y
dos AddField, sin otra operación pendiente. Respaldo y comparación de las 56 tablas
anteriores:1764filasTEST/748producción intactas;16metadatos nuevos por base, tres tablas
nuevas vacías, ningún correo heredado verificado. Activación TEST → producción y seis
recorridos públicos por dominio correctos. Flags de cuenta/correo apagados, registro y
login conservados; Cloudflare/no-store y TEST/noindex verificados. Evidencia separada en
la carpeta anterior y [estado operativo](production-runtime.md). El rol aislado ya no
puede crear bases. Servidores de revisión cerrados y pruebas ficticias pendientes revocadas.

#80 sigue abierta. Para activar faltan cuenta y dominio/remitente validados de Resend,
clave dedicada guardada privadamente, claves de cifrado distintas por instancia y límites
cuya suma respete la cuota del proveedor. Después: verificar solicitud/recepción/confirmación
real en TEST y fallo/reintento sin duplicación; preparar worker y purgas acotados, bajo los
usuarios exclusivos de Radar, antes de abrir producción. La activación debe actualizar el
aviso si cambia proveedor, finalidad o conservación. No hay timer ni entrega real activos.
