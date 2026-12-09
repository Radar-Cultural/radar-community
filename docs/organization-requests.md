# Alta y acceso inicial a organizaciones (#88)

Decisión previa al código. Una solicitud privada no crea una identidad pública ni concede
membresía. Radar conserva cuenta, solicitud y decisión; Luna y otros clientes no reciben
estos datos ni comparten identidad personal.

## Cuenta, estados y revisión

Crear, editar y enviar requiere cuenta personal activa, perfil difusor, contribuciones,
aviso configurado y `ORGANIZATION_REQUESTS_ENABLED`. Lectura propia y retirada siguen
disponibles con recepción pausada. Navegador usa sesión y CSRF; otros objetos devuelven 404.
No hay escrituras anónimas ni autenticación nueva de clientes externos.

El tipo es `create` o `claim`; el objetivo es inmutable. Para reclamar se elige una identidad
ya pública/verificada. Se captura nombre y descripción propuestos, sitio opcional, vínculo
con la organización y hasta cinco fuentes públicas. Texto plano, sin archivos o documentos
personales; no se descargan URLs. Se reutilizan validadores puros de texto/URL, sin activar
la recepción de propuestas. No se solicita otro correo en el trámite: al aprobar un alta, el contacto privado del perfil
se toma del correo actual de la cuenta; no se expone públicamente.

Estados: `draft → submitted → approved/rejected`; la persona puede retirar un borrador o
envío. Un envío caduca a los 90 días; los terminales no se reeditan. Enviar exige dos booleanos
reales de exactitud y autorización, guarda versiones y huellas HMAC de correo/credencial.
Cambiar correo o contraseña impide aprobar ese envío; también se revalida que la cuenta
siga activa, sea personal y mantenga el perfil difusor.
No verifica automáticamente el correo ni acredita titularidad legal o de marca.

Admin requiere permiso específico de revisión; aprobar también exige verificar organizaciones
y añadir membresías (y crear perfil para altas). Nadie revisa su propia solicitud. Se
confirman explícitamente control de cuenta y representación, método, fuentes y nota privada.
La respuesta para la persona es distinta de las notas internas. Una sola decisión bajo
bloqueo; no se interpreta el contenido del solicitante como instrucción para aprobar.

El acceso inicial sólo se concede si no hay ancla heredada ni membresías históricas.
Un equipo existente usa invitaciones: la reclamación no revive accesos ni transfiere roles.
Una alta cuyo nombre ya corresponde a otra identidad se detiene en revisión; la API propia
no enumera identidades privadas. La aprobación crea un perfil verificado sin usuario
organizacional compartido y una membresía administrativa personal. No otorga permisos
editoriales, copia eventos ni cambia organizadores, fuentes o equivalencias Wikidata.

## Cuotas, concurrencia y conservación

Veinte solicitudes activas y diez creaciones/hora por persona; hasta cinco envíos/24h.
Retirar no reinicia esas ventanas. Huella normalizada por persona/objetivo evita duplicados
activos. Throttle y límites Nginx/Cloudflare complementan, no sustituyen estas cuotas.
Orden de bloqueos: persona → catálogo → organización → solicitud para revisión; las
operaciones propias toman persona → solicitud. En PostgreSQL, la persona usa
`FOR NO KEY UPDATE`: serializa cambios sin bloquear las referencias FK al revisor en
revisiones cruzadas. Esa carrera tiene una prueba con barrera antes del catálogo. Revisión revalida metadatos tras bloquear.

Purga acotada: borradores sin actividad de 90 días, envíos vencidos a `expired`, y terminales de 180 días
anonimizados a `purged` (ID/tipo/estados/fechas, sin persona, contenido o notas). No borra
organizaciones, membresías, usuarios o eventos. Auditoría de accesos conserva el propósito
separado de seguridad del equipo. Dos tablas aditivas, sin backfill ni modificación de datos
heredados; la migración debe probarse con filas y credenciales existentes.

La API propia pagina 1–100 y nunca expone revisores, notas, huellas o solicitudes ajenas.
Sólo muestra respuesta y estado propios. No crea historial de búsqueda; URLs pueden aparecer
en logs técnicos con la política vigente. Los respaldos contienen datos privados y mantienen
sus controles. La UI recuerda pedir fuentes públicas y no ofrece carga de documentos.

## Activación

La recepción tiene flag separado, apagado por defecto fuera de desarrollo. Se habilitó en
TEST y después producción tras la validación descrita al final, con textos y limpieza actualizados.
El aviso se versiona como `2026-12-08-organizations`; se mantiene la versión anterior de
aceptación de las cuentas existentes. Los envíos nuevos registran las versiones vigentes
como contexto de sus declaraciones. La UI enlaza ambos documentos antes de enviar.

No depende de Resend: la persona consulta estado en su cuenta y la revisión es manual.
No promete correo ni tiempos de atención; #80 conserva el envío real pendiente. Al pausar,
se mantienen lecturas/retiradas y el rechazo editorial, pero se detienen nuevas aprobaciones.

El perfil sin biografía usa metadatos genéricos de consulta; JSON-LD no inventa descripción.
El contrato autoritativo vive en backend/openapi.yaml. #18 conserva transferencia, correcciones,
piloto real y el resto del alcance privado que no acredita una solicitud por sí sola.


## Operación de conservación

`manage.py purge_organization_requests --limit 1000` procesa como máximo mil solicitudes
por ejecución, con revalidación bajo bloqueo de persona y solicitud. Los servicios y timers
exclusivos de Radar en `ops/systemd/radar-community-organization-requests-*` programan una
pasada horaria por instancia, aun con recepción pausada y sin depender de Resend. Antes de
instalarlos hay que verificar unidades, comando sobre el candidato y bases separadas; no
se declaran activos sólo por existir en Git. Si el rollback no tiene el comando, la condición
de ruta impide ejecutar un código ausente. Supervisar backlog y aumentar frecuencia acotada
si el volumen lo requiere. La conservación se aplica al tratamiento activo; los respaldos
mantienen su rotación y acceso restringido documentados.


## Verificación local previa a GitHub

416 pruebas completas pasan en SQLite (90,723 s, 16 omisiones) y PostgreSQL 18.7 temporal
(107,522 s, dos omisiones). Incluyen migración desde accounts0009 con credenciales, equipos
y cola heredados intactos; CSRF y otra cuenta; cambios de correo/contraseña; límites que
sobreviven a retirada; decisiones y reclamaciones concurrentes y revisión cruzada con FK.
La página máxima de cien solicitudes mantiene cuatro consultas SQL incluso con perfiles.
Instalación fijada, formato, lint, tipos, tres archivos de pruebas Node y build pasan.
Permanece únicamente el aviso previo de tamaño del chunk MapLibre.

Seis recorridos Chromium verifican borrador, edición, dos declaraciones, envío y retirada
con foco en 1440×900, 768×1024 y 390×844, claro y oscuro. La aprobación de Admin y recarga
de equipo se verifican con un doble FICTICIO local explícitamente identificado; no acreditan
una organización real. Ocho recorridos ES/EN/FR/PT revisan panel y privacidad, movimiento
reducido, búsqueda sin resultados y elección de identidad pública; un 503 simulado se
recupera. El build compilado guarda un borrador y, con flag real apagado, conserva consulta
y retirada sin creación/edición. No hay desbordes ni errores JS o 5xx inesperados.

Los perfiles son aislados, con SQLite propia y sólo tres seed_demo_events; ninguna cuenta,
clave, membresía o aprobación ficticia se traslada al servidor. Durante repetición de QA se
alcanzó el throttle de autenticación previsto: se reinició sólo el servidor aislado, sin
modificar límites de producción. Las capturas de viewport se inspeccionan separadamente de
capturas largas de elemento, que pueden incluir la cabecera fija al desplazarse.
La evidencia JSON está en `docs/evidence/2026-12-08-organization-requests/`. GitHub, ARM,
activación y timers se reportarán después de observarlos; no son inferencias del build.


## Despliegue observado

[PR89](https://github.com/Radar-Cultural/radar-community/pull/89) integrado como main
`ed7ab06da24e12c172b2d1766b51d8b962296d16`. CI del PR48219826698 y de main48220346834
verdes; dos jobs correctos en cada workflow. El runtime backend/frontend coincide con main.
El candidato `20261208-org-requests-ba32184` contiene 363 archivos verificados y pasó
416 pruebas ARM/Python3.13/PostgreSQL17 (94,290 s, dos omisiones) en una base aislada.
El rol de validación quedó sin CREATEDB al terminar.

Respaldos frescos y plan allowlist `accounts0010`: dos CreateModel y una AddConstraint
sólo sobre la tabla nueva. Comparación de las 59 tablas anteriores: 1.780 filas TEST y 766
de producción intactas, sin cambios o bajas; doce metadatos nuevos por base y dos tablas
nuevas inicialmente vacías. Ninguna aprobación, cuenta o evento ficticio se trasladó.
El catálogo conserva 258 publicaciones TEST y 50 de producción; no hubo importación.

TEST y producción usan el mismo release. La recepción quedó abierta, con nueva versión del
aviso, registro y contribuciones existentes; correo real y recuperación/verificación por
correo siguen apagados. Sólo cambian STATIC_ROOT, ORGANIZATION_REQUESTS_ENABLED y
PRIVACY_NOTICE_VERSION; las demás líneas del entorno se conservan. No se editaron Nginx,
Cloudflare ni otros despliegues. Se instalaron únicamente los dos servicios y dos timers
horarios nuevos de Radar, con hashes iguales a main, verificación systemd, una ejecución
correcta y estado enabled/active observado. Cada pasada procesa hasta mil solicitudes.

La auditoría pública comprobó cuenta/aviso y directorio/perfiles en seis tamaños/temas por
dominio, sin desbordes, errores JS/HTTP inesperados ni escrituras de API. Cuenta anónima
no recibe el panel privado y GET propio responde403/no-store mediante Cloudflare DYNAMIC;
registro visible no equivale a una cuenta creada en producción. TEST conserva Luna con
siete eventos difundidos y seis imágenes reales; producción conserva su directorio realmente
vacío. La aprobación positiva sigue probada con el doble local, no con una identidad pública
inventada. El metadato de Luna sin biografía se verifica aparte, sin inventar descripción
JSON-LD. La evidencia de operación y público está en la carpeta de este módulo.

Servidores propios8014/5187/5188 cerrados; no se operó sobre los puertos8000/5173 del propietario.
#80 sigue pendiente de transporte real. #18 permanece abierta para el piloto humano,
correcciones/transferencias y el resto del alcance organizacional. Este bloque no acredita
aptitud institucional completa ni una prueba de carga masiva, restauración o entrega de correo.
