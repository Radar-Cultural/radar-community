# Recopilación editorial de fuentes culturales (#23)

## Decisión previa a la implementación

Radar conserva la autoridad del catálogo. La recopilación es una CLI para personal editorial y
un registro privado en Django Admin; no abre endpoints ni escrituras anónimas, no necesita una
ruta nueva de OpenAPI y no copia cuentas, credenciales ni preferencias de Luna. La publicación
sigue requiriendo una decisión humana con los permisos editoriales existentes. La bandera
`HARVESTING_ENABLED` está cerrada de forma predeterminada, incluida producción mientras falten los
datos legales reales. Las pruebas la habilitan expresamente en bases aisladas.

La primera versión **sólo lee archivos locales regulares**. No descarga URLs, no sigue `next`,
no ejecuta JavaScript, no expande contextos JSON-LD, no interpreta XML ni carga `itemref` externo. El perfil microdata admite una propiedad
por elemento, atributos no repetidos y etiquetas balanceadas; perfiles más amplios se rechazan
explícitamente.
Las URLs son referencias verificables, no instrucciones de red. La recolección remota requeriría
otra decisión sobre allowlist, IP pública fijada durante conexión TLS, redirecciones, límites y
reintentos. Una URL pública no concede una licencia.

## Contrato de entrada

Una fuente registrada define slug, nombre, base HTTPS de origen, formatos permitidos, zona IANA
opcional documentada, autorización y derechos por campo. Cada licencia incluye `id`, `evidence`
(URL o referencia documental) y crédito cuando corresponda. Los formatos de esta fase son:

- `jsonld`: objeto Event/EventSeries/Festival, lista o `@graph` de objetos locales. Admite
  `subEvent` completo y `superEvent` por identificador; no recorre enlaces remotos.
- `microdata`: HTML con `itemscope`, `itemtype` Schema.org y `itemprop`; los elementos visibles,
  `content`, `datetime` y enlaces locales se leen sin ejecutar recursos. No se confunde con
  JSON-LD embebido. `itemref` se rechaza para evitar reconstrucciones ambiguas.
- `luna-v1`: envoltura `version:1`, `source:{id,url,name}`, `snapshot_revision`, `items` y
  `next`, según el contrato coordinado `docs/public-cultural-export.md` del proyecto Luna.
  Cada ítem contiene `source_id`, `source_revision`, `status`, `updated_at`, `time_zone`, licencias y
  evento Schema.org, o un recibo mínimo explícito `withdrawn`. No se descarga `next`.

Los eventos requieren ID estable (`@id` o source_id), URL fuente del mismo origen autorizado,
nombre, descripción autorizada, fecha con offset, zona IANA en `time_zone` del registro Luna (o la configuración
verificada de fuente para Schema.org/microdatos), organizador, modalidad y ubicación/enlace, entrada gratuita explícita o
ofertas completas. No se inventan fechas, lugar, moneda ni derechos para completar registros.
Una ubicación física puede no tener coordenadas; no se geocodifica por inferencia. No se inventa `eventSchedule` para transportar la zona de
una ocurrencia: fechas con offset e IANA editorial son datos distintos.
Sólo se conservan campos entendidos del modelo de Radar; propiedades no mapeadas se registran
como avisos privados para que una persona evalúe la pérdida de fidelidad.

Límites: 2 MiB por archivo UTF-8, profundidad JSON/HTML 32, presupuesto global de salida de 2 MiB y 30 000 pasos/1 000
referencias JSON-LD (incluidas ramas no expandidas), 100 eventos/recibos y 10 000 nodos HTML,
100 propuestas nuevas por fuente y día y 10 000 IDs por fuente. No se abren archivos especiales ni
symlinks. El texto microdata se cuenta por cada consumidor antes de acumularlo, evitando que
anidar propiedades multiplique el documento. El análisis y normalización se hacen antes de
tomar el bloqueo del catálogo; la configuración se revalida dentro de la transacción. Una página ausente o vacía nunca retira eventos. Las páginas se entregan por separado;
un origen distinto en `next`, referencias relativas ambiguas, IDs repetidos conflictivos y
versiones de origen iguales con contenido diferente son errores.

## Estado, idempotencia y publicación

`Source` representa la configuración autorizada. `Run` registra digest del archivo, método,
actor, contadores y fecha; no guarda ruta local ni contenido bruto. `Record` une un ID estable de
fuente con un UUID canónico de Radar; los UUID, URN UUID y el `@id` UUID público de Luna
se normalizan para reutilizar el registro al comparar métodos, conservando la URL fuente; `Revision` conserva el payload normalizado, derechos,
procedencia, hash de contenido, base del catálogo y decisión.

Recopilar crea propuestas `pending_review` o `quarantined`, nunca eventos públicos. Mismo recibo remoto y
misma revisión de origen/configuración local es reintento sin duplicación. El hash del recibo
remoto se conserva separado del hash normalizado: tras cambiar una autorización local se
rechaza primero una propuesta pendiente y se puede recopilar la misma revisión remota para
revalidarla con la configuración nueva. Un cuerpo remoto diferente en la misma revisión
siempre genera conflicto, incluso tras limpiar el payload antiguo. Un cambio crea otra revisión; una revisión
pendiente anterior debe resolverse antes de aplicar la nueva. La falta de derechos o campos
obligatorios bloquea la publicación en cuarentena; se corrige el archivo y se importa otra
revisión, sin modificar evidencia previa. Las revisiones obsoletas no sustituyen una posterior.

El editor debe elegir aceptar o rechazar y documentar el motivo. Aceptar un upsert requiere
permisos de revisión y publicación de eventos y aplica borrador → revisión → publicado en una
transacción; la versión pública anterior se conserva hasta el commit. Se reutiliza el protocolo
global de bloqueo de catálogo antes de bloquear fuente, registro o evento. La revisión guarda
un snapshot del evento: cualquier cambio editorial posterior genera conflicto, incluso una
retirada de moderación, que no puede ser deshecha por el importador. UUID y autor original no
se reemplazan. Cambiar la fecha conserva el historial existente. Relaciones de serie se
resuelven sólo contra registros aceptados de la misma fuente; se revisa primero el padre.

Aceptar un recibo `withdrawn` archiva explícitamente la ficha enlazada y conserva UUID,
procedencia e historial. Rechazar no cambia el catálogo. Ninguna lista parcial se interpreta
como estado completo. Los eventos revisados alimentan las mismas API, fichas, widget y
representaciones públicas existentes; no hay otra autoridad ni una sincronización automática
que se finja activa.

## Programa interno de una función

Antes de ampliar la implementación, se acuerda conservar `subEvent` de una ocurrencia como
programa básico de `EventScheduleItem`, con hasta 100 títulos, inicios, finales opcionales y
posiciones. Todos los horarios usan la zona IANA revisada de la ficha, deben respetar sus
límites temporales y compartir identidad de ficha, sede, modalidad, estado y entrada. No se
crean funciones independientes ni nuevas obras/intérpretes para representar ese programa.
Un horario con sede, entrada, estado, URL independiente, anidamiento o recurrencia distintos
se pone en cuarentena: omitirlo cambiaría la disponibilidad real. `eventSchedule` de recurrencia
sin expansión explícita de fechas también requiere revisión del modelo y no se publica como
si sólo existiera un inicio. Las series/festivales genéricos conservan su flujo de funciones
independientes; el programa interno sólo pertenece a una ocurrencia.

La aceptación conserva el programa en la misma transacción editorial, de modo que API,
Schema.org y descubrimiento vean las sesiones futuras. El iCalendar actual de una ocurrencia
sigue exportando su fecha raíz y no todas sus actividades internas; esa diferencia debe
registrarse al comparar formatos, sin prometer conservación completa de programa en ICS. Omitir `subEvent` preserva
el programa existente. Una lista explícita sólo puede actualizar o eliminar filas importadas
que sigan intactas desde la aceptación anterior; las actividades editoriales se conservan y
una colisión de posición con contenido diferente genera conflicto. Una fila importada que
una persona haya corregido pasa a protección editorial y no se sobrescribe ni se elimina.
Las filas conservadas deben seguir siendo compatibles con las fechas nuevas de la ficha,
o se rechaza la revisión en su conjunto.

La revisión guarda únicamente IDs/posiciones y hashes de las filas importadas aplicadas como
`applied_schedule` privado. Esa vinculación técnica mínima se conserva al limpiar payloads
antiguos para no perder la protección de trabajo editorial; no conserva títulos ni horarios.
La ausencia de una vinculación comprobable se trata como actividad editorial. No se añaden
tablas ni campos y no se modifica programación histórica para habilitar esta capacidad.

## Derechos y privacidad

`facts` y `description` necesitan derechos y evidencia explícitos por ítem o una declaración
registrada de fuente que realmente cubra esos campos. `CC0-1.0` se mapea a CC0; un permiso
registrado sólo permite publicar con `permission-recorded`, sin declarar licencia abierta.
La copia de descripciones CC BY/SA se deja en cuarentena porque el modelo actual no representa
su atribución completa como texto. Las imágenes sólo se incorporan con licencia CC0/BY/SA,
fuente y crédito; si falta algo se omiten y se registra el motivo. No se descargan medios.
Los QID/`sameAs` importados son referencias no verificadas, nunca se convierten automáticamente
en equivalencias públicas. No se crean personas, cuentas ni suscripciones externas.

Payloads, evidencia, actor, errores y decisiones son privados de personal autorizado; el
catálogo sólo expone sus campos públicos existentes. Se rechazan contenido HTML activo,
secretos reconocibles y caracteres de control. Las referencias de actor de recopilación/configuración usan SET_NULL al eliminar la cuenta; no
bloquean por sí mismas la eliminación y conservan la decisión sin identidad. Los eventos
publicados siguen la política editorial existente de autoría. No se registran tokens ni la ruta local del
archivo. Se guardan hashes y auditoría para reconciliación; los payloads cerrados de hace
180 días pueden limpiarse con `purge_harvest_revisions --dry-run`/`--apply`. La limpieza conserva la vinculación técnica `applied_schedule` (IDs/posiciones/hashes) y no
elimina registros, UUID, recibos ni decisiones y no se instala como cron. La eliminación legal
requiere el procedimiento de privacidad vigente; no se ejecuta purga en producción por esta tarea.

## Operación

1. Configurar fuente mediante `configure_harvest_source` y una declaración JSON de derechos,
   con actor editorial explícito. La opción predeterminada muestra un plan sin escribir;
   `--apply` registra la configuración y su revisor.
2. `harvest_events --source SLUG --format jsonld --file ARCHIVO --actor USUARIO` valida y
   muestra el resultado sin persistir. Añadir `--apply` guarda propuestas y auditoría.
3. Inspeccionar revisiones privadas en Admin y ejecutar `review_harvest_revision UUID
   --decision accept|reject --reason TEXTO --actor USUARIO`. Aceptar no es una operación
   automática de importación. Admin proporciona la misma decisión con CSRF.
4. Ante conflicto, rechazar la revisión anterior y recopilar una versión nueva tras revisar
   cambios. Nunca usar SQL directo, `--fake`, borrar filas o editar el hash para forzar publicación.

La migración sólo añade tablas e índices. No modifica eventos existentes. Las pruebas aisladas
cubren los tres métodos, derechos, duplicación, cambios, retirada, permisos, límites, fuentes,
conflictos y flujo hasta las representaciones públicas. El test local no demuestra despliegue,
conexión con un sitio de terceros ni licencia real de una fuente.

## Conexión acotada de Luna y publicadora

`Source.publisher` es opcional y sólo admite una organización verificada, asignada por
personal con permiso de verificación. La revisión vuelve a comprobar su vigencia.
La publicadora se distingue del organizador real: Luna no se convierte en organizadora
de un evento de BUAP por difundirlo. La migración añade una FK nullable con PROTECT.

`sync_luna_export --actor <editor> [--apply]` sólo funciona para la instancia TEST y su
PostgreSQL local 55433. Lee los dos endpoints públicos fijos de Luna, sin redirects,
con límites de bytes, páginas y tiempo. Comprueba la revisión global de la instantánea
antes de escribir y prepara revisiones privadas; nunca publica automáticamente.
Requiere la fuente existente `luna-reviewed-puebla` con formato `luna-v1` autorizado.
No usa cuentas, cookies ni secretos de Luna. El par fuente+UUID normaliza `urn:uuid:` y
UUID simple a la misma identidad; revisiones repetidas no crean otro evento. Un listado
vacío no retira fichas. Sólo un recibo explícito permite proponer una retirada revisada.

El widget es una vista de lectura, no una entrada a la BD. La nueva sección `/radar/`
de Luna ofrece el widget de Radar y sus exportaciones; `/oleexport/widget/` ofrece
sólo registros de Luna aprobados para exportar. El despliegue de Luna y la aprobación
de sus registros son pasos distintos de instalar el consumidor de Radar.

### Preparación de imágenes abiertas

La cola conserva URL original, licencia y crédito de cada imagen representable.
`prepare_event_images --actor <editor> [--apply]` prepara fuera de la transacción
las imágenes autorizadas pendientes y las existentes en TEST. La conexión automática
de Luna prepara las imágenes antes de recopilar el lote. La revisión exige WebP
preparado, sin modificar los recibos originales ni sus hashes. Se conserva la fuente
y el crédito; la URL pública apunta a la copia optimizada.

Descargas HTTPS limitadas a hosts explícitos (`REVIEWED_IMAGE_SOURCE_HOSTS`, por
defecto sólo Luna), resolución DNS exclusivamente pública con IP fijada y TLS SNI
verificado, sin redirects. Límites: 12 MiB, 24 megapíxeles, una sola imagen, máximo
2560 px, calidad WebP 92 y eliminación de EXIF. Escritura atómica, reutilización por
URL y ninguna descarga en una transacción de revisión. La caché privada está fuera
del release (`REVIEWED_IMAGE_CACHE_ROOT`). Una imagen en cola nunca se sirve: el
endpoint exige una ficha todavía pública que la autorice y responde no-store.

Una URL de Artsdata sin licencia de imagen no hereda CC0 del dataset de hechos.
No se agrega una foto sustituta ni se eliminan eventos existentes sin foto. El
resultado de las seis imágenes de Luna y la revisión de los lotes Artsdata se
registran por separado; datos de imágenes desconocidos requieren evidencia antes
de su publicación.
