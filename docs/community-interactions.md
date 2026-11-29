# Interacciones de Community: decisión de arquitectura

Issues: [identidad y contribución](https://github.com/Radar-Cultural/radar-community/issues/12), [mapa](https://github.com/Radar-Cultural/radar-community/issues/13) y [widgets](https://github.com/Radar-Cultural/radar-community/issues/14).

## Cuentas y publicaciones

La sesión de navegador pertenece al mismo origen que la API. El servidor entrega una cookie de sesión `HttpOnly` y un token CSRF; toda mutación, incluido registro y acceso, exige CSRF. No hay tokens de larga duración en el navegador ni una identidad compartida con Luna. Una persona crea una cuenta, activa voluntariamente su perfil difusor y envía borradores propios. El equipo editorial conserva la única facultad de publicar. Las organizaciones y su verificación se crean en Django Admin; una organización no se autoverifica. Los equipos usan membresías e invitaciones de cuentas personales según [roles y atribución](organization-teams.md). El ancla de cuenta organizacional heredada se conserva opcionalmente.

El aviso integral, la entidad responsable, el domicilio y el canal de derechos siguen pendientes. Por ello, el registro público queda desactivado en producción hasta una decisión legal verificable. El código puede probarse localmente con `DEBUG=True`. No se declara consentimiento válido con un texto provisional.

Los eventos presenciales e híbridos necesitan un lugar con país ISO de dos letras y coordenadas válidas; los en línea e híbridos necesitan URL. Todos necesitan zona IANA del horario. El formulario recoge hora local del evento y la convierte a instante UTC. La agenda presenta el instante en la zona local del visitante y permite ver también la zona del evento. Una contribución pasa por `draft → in_review → published` bajo permisos editoriales; el autor no modifica un evento una vez enviado sin devolución a borrador.

## Descubrimiento geográfico

La geolocalización sólo se solicita al pulsar la acción correspondiente. La aplicación no asocia
la posición con la cuenta ni la guarda en almacenamiento local o en una tabla de personas; las
coordenadas viajan en la URL y pueden aparecer en registros operativos. La política de registros y
su retención deben definirse con el aviso integral. El endpoint geográfico filtra
`Event.objects.public()`, exige latitud y longitud válidas, un radio y una ventana temporal
acotados, y pagina resultados. La lista accesible acompaña al mapa. El proveedor de teselas y su
atribución deben estar definidos antes de publicar el mapa a escala.

## Widgets

La configuración se expresa en la URL del iframe y sólo admite filtros enumerados y límites pequeños. La vista Django `/api/v1/widgets/preview/` consulta el catálogo público; no utiliza cookies, no expone borradores y no necesita privilegios de origen. El generador muestra vista previa, tamaño adaptable y un código para copiar. Los datos se actualizan al cargar y respetan las retiradas del catálogo público.

Los detalles de filtro, licencia de imágenes, ausencia de seguimiento, retirada y límites
están en [widgets del backend](widgets-backend.md). El generador Vue existente no se
modifica en esta tarea; la nueva API devuelve código de inserción validado.

## Preferencias y privacidad

La persona declara categorías, lugares, idiomas y modalidades en `/me/preferences/`;
puede exportar mediante GET, corregir con PATCH, desactivar o borrar con DELETE.
No se infieren intereses de clics, asistencia ni historial. El descubrimiento anónimo
usa una mezcla temporal de UUID sin perfil persistente. Los recorridos caducan a los
15 minutos y se borran con la limpieza programada. No se envían gustos a Wikidata.

Antes de habilitar producción, el aviso integral debe identificar al responsable y
contacto, describir finalidad y retención de cuentas, invitaciones (email, siete días),
auditoría y preferencias; explicar exportación/corrección/borrado y solicitudes de
retirada. La aceptación de exactitud y derechos al enviar un evento guarda versiones
de términos/conducta; los valores `development-only` son sólo para pruebas y no
constituyen textos legales definitivos. El backend no incorpora envío de correo.

## Dependencias para publicar

Además de los tests y la revisión visual, faltan entidad responsable, domicilio y contacto de privacidad, licencia del repositorio, proveedor de teselas y despliegue del backend. Ninguna de esas piezas se presupone resuelta por un build local.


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
