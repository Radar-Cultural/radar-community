# Eventos complejos y enlaces de identidad

Decisión para #5, #15 y #17. El UUID de Radar conserva la identidad canónica.

## Estructura

`CreativeWork` describe una obra opcional; `Performer`, un artista o agrupación pública.
`Event` representa tanto agrupaciones (`series`, `festival`) como funciones concretas
(`occurrence`, valor predeterminado para todos los registros heredados). `parent` enlaza
una función o agrupación con otra agrupación. La jerarquía admite cuatro niveles, sin
ciclos. `EventScheduleItem` es programa interno, sin entrada ni sede propias; una
actividad que necesita ficha propia debe ser otra función `Event`.

No hay herencia implícita de fechas, sede, modalidad ni entradas. Cada función guarda
sus valores completos; copiar datos compartidos al crearla nunca modifica sus hermanas.
Una gira puede usar distintas zonas IANA, monedas, sedes y enlaces virtuales. Las
agrupaciones guardan su rango editorial y no anuncian una oferta de entrada global.
`admission_options` conserva el formato JSON compatible y admite `availability` con
valores Schema.org acotados. `accessibility` es texto público revisado, no información
de salud sobre personas asistentes.

Cada cambio persistido de `starts_at` añade `EventDateChange`. No se reescribe el historial.
La API devuelve `previous_start_dates`; JSON-LD usa `previousStartDate` al reprogramar.
Cambiar el estado a cancelado o aplazado conserva la ficha y sus fuentes.

`Event.save()` serializa las modificaciones de jerarquía con un bloqueo transaccional
de PostgreSQL y vuelve a leer los ancestros, incluso si el formulario conservaba una relación en caché,
antes de validar ciclos y profundidad. SQLite serializa escrituras.
No usar SQL directo, `bulk_update()` ni `QuerySet.update()` para cambiar relaciones o fechas:
estas vías eluden validación e historial. Las migraciones nuevas sólo agregan campos y
tablas, sin reemplazar UUID, borrar filas ni usar `--fake`.

## Lectura y compatibilidad

Sólo `Event.objects.public()` alimenta vistas públicas. Comprueba la publicación y
visibilidad de todos los ancestros; retirar una serie oculta inmediatamente sus funciones
en listas, detalle, fichas Django, sitemap, JSON-LD, RDF y calendarios. No publica
automáticamente los hijos cuando se publica un padre.

La lista normal muestra funciones; `event_kind=series|festival|occurrence` permite elegir
la clase. `parent=<UUID>` filtra hijos directos y `events/{slug}/occurrences/` devuelve
funciones descendientes paginadas. Los filtros de fecha y lugar se aplican a funciones
concretas. Las fichas de agrupaciones enlazan a cada función y a la lista paginada.
El calendario de agrupación contiene VEVENT de sus funciones públicas, cada uno con su
propio UID; rechaza agrupaciones con más de 500 funciones para evitar exportaciones
sin límite. El programa interno no produce una segunda ficha duplicada.

Los clientes existentes conservan los campos anteriores; los nuevos son aditivos.
Para sincronizar, usar UUID y `updated_since`, y volver a comprobar los UUID ya guardados:
una ficha retirada responde 404 y debe quitarse del catálogo local. Un cambio de padre
puede ocultar varios hijos sin cambiar sus fechas `updated_at`; `updated_since` por sí
solo no es un registro completo de retiradas. Las respuestas de contenido usan
`Cache-Control: no-store`. No hay todavía un feed persistente de tombstones.

## Schema.org

Se emiten `Event`, `EventSeries`, `Festival`, `CreativeWork`, `Person` o `PerformingGroup`,
`subEvent`, `superEvent`, `workPerformed`, `performer`, `offers`, estados y fechas anteriores.
Las agrupaciones sólo enlazan hijos públicos y la obra/artista sólo se incluye si está
marcado como público. Cada función tiene URL canónica, marcado y calendario propios.
No se utiliza `PerformanceWork` como si fuera un tipo estable de Schema.org.

Se contrastaron tipos y dominios de propiedades con el vocabulario oficial. `abstract`
y `license` pertenecen a CreativeWork: se representan en la WebPage de Radar en
`subjectOf`, sin atribuir esa licencia a la página fuente. La accesibilidad del evento
se muestra como texto visible y en `description`, sin aplicar `accessibilitySummary`
(que describe accesibilidad de obras) a Event.

La validez semántica no garantiza resultados enriquecidos de Google. Estos requieren
una función concreta, información visible coherente y cumplir los requisitos vigentes;
los eventos sólo virtuales siguen siendo válidos para Radar.

## Conciliación de Wikidata

`ExternalIdentity` guarda QID, una sola entidad destino (lugar, organización, obra,
artista, evento o audiencia), fuente, estado, revisión y última comprobación.
Un destino admite como máximo una correspondencia verificada. Los estados son
sugerida, verificada, rechazada y desvinculada. `IdentityDecision` registra decisiones.
Los campos QID heredados se conservan; la migración los copia como candidatos privados,
nunca como equivalencias aprobadas. Los `same_as` y enlaces generales heredados no se
convierten en `sameAs` automáticamente.

El endpoint editorial de búsqueda tiene permisos, límite de cinco candidatos, una
consulta acotada, caché de 15 minutos y timeout de cuatro segundos por petición.
Devuelve nombre, descripción, tipo y coordenadas cuando existan, con fuente explícita.
No escribe en Wikidata, no copia fichas ni imágenes y no necesita credenciales OAuth.

Flujo: buscar candidatos → crear correspondencia sugerida en Django Admin → comparar
nombre, tipo, sede y fuente → documentar motivo → acción «Confirmar correspondencia exacta
y verificar QID». Sólo quien tenga `catalog.verify_externalidentity` puede confirmarla.
Se comprueba que el QID todavía existe. Homónimos o ambigüedades permanecen sugeridos o
se rechazan. Modificar QID, fuente o destino invalida la revisión. La acción de
desvinculación retira la referencia de la salida pública, conservando el historial.

Los errores de proveedor devuelven 503 al buscar o un mensaje en Admin al revisar;
no fabrican coincidencias. Volver a comprobar periódicamente las referencias con la
acción de verificación; `checked_at` permite localizar revisiones antiguas. Si una
entidad cambia o desaparece, revisar el destino y desvincular la equivalencia previa.
No hay un proceso automático de comprobación en segundo plano.

## Evaluación LOD

| Vía | Beneficio | Coste y riesgo | Decisión |
| --- | --- | --- | --- |
| Exportar JSON-LD/RDF de Radar | Interoperabilidad y referencias persistentes | Mantener contrato, coherencia y retiradas | Implementada para contenido público |
| Enlazar Wikidata | Distinguir entidades y conectar idiomas/catálogos | Homónimos, datos cambiantes y revisión editorial | Conciliación humana; no importación masiva |
| Importar/exportar Artsdata | Red de artes escénicas y API de conciliación | Correspondencias y licencias por procedencia; dependencia externa | Primer lote manual revisado sólo en pruebas; sin sincronización automática. Véase [external-operations.md](external-operations.md) |
| Exportar/importar OLE de Hinto | Distribución entre agendas con formato común | Adaptador, licencias, atribución y publicación de URLs fuente | Pospuesto; no se afirma compatibilidad OLE por emitir JSON-LD |
| Copiar imágenes de Commons | Recursos visuales reutilizables | Cada archivo tiene licencia y créditos propios | Fuera de esta fase; un QID no autoriza copiar imágenes |

Los datos estructurados de Wikidata se ofrecen bajo CC0. Esto no cambia la licencia de
las descripciones ni imágenes que aportan los organizadores. Artsdata publica condiciones
de contribución con CC0 y/o licencias copyleft del contribuyente: comprobar cada origen
antes de incorporar o redistribuir datos. Hinto describe OLE bajo CC BY-SA 4.0 y exige
visibilizar las interfaces fuente utilizadas; no deducir de ello una licencia universal
para todos los carteles y descripciones transportados.

Para visitantes, los vínculos ayudan a explorar entidades; pueden existir huecos o errores
de cobertura. Para difusores, reducen duplicados pero añaden revisión de fuentes. Para
organizadores, preservan atribución y funciones individuales, con esfuerzo de mantenimiento.
Para organizaciones publicadoras, facilitan reutilización y distribución, con obligaciones
de corregir datos, gestionar permisos y respetar derechos. Cuentas, membresías y preferencias
permanecen privadas en Radar; no se envían a Wikidata ni a agendas externas.

## Referencias verificadas

- [Django 5.2: transacciones](https://docs.djangoproject.com/en/5.2/topics/db/transactions/)
- [Schema.org Event](https://schema.org/Event), [EventSeries](https://schema.org/EventSeries), [vocabulario oficial](https://schema.org/version/latest/schemaorg-current-https.jsonld)
- [Google Event](https://developers.google.com/search/docs/appearance/structured-data/event)
- [Wikidata: acceso a datos](https://www.wikidata.org/wiki/Wikidata:Data_access)
- [Artsdata: conciliación](https://docs.artsdata.ca/architecture/reconciliation.html) y [condiciones](https://kg.artsdata.ca/en/doc/contributor-conditions)
- [Hinto: OLE](https://www.hinto.ch/en/arbeiten-mit-hinto/hinto-erklaert/ole-in-detail-70.html)


## Descubrimiento y preferencias (#19)

La agenda cronológica permanece en `/events/`. `/events/discover/` usa un nuevo orden
aleatorio por recorrido para visitantes, sin cookies ni perfiles persistentes anónimos.
Con sesión, sólo pondera preferencias propias explícitas y habilitadas: categoría (8),
lugar (4), idioma (2) y modalidad (2). Un perfil vacío, sin coincidencias, desactivado o
`mode=random` vuelve a la mezcla amplia. No se consulta historial, clics, asistencia,
favoritos ni pagos. Cada resultado explica si corresponde a gustos declarados o a
exploración; un 20 % de puestos se reserva a exploración cuando hay candidatos.

El trabajo por recorrido se limita a una muestra aleatoria de hasta 500 funciones
futuras o en curso, excluyendo canceladas y aplazadas. `sampled` indica cuándo el
catálogo excede ese límite. No representa un ranking de popularidad ni un muestreo
uniforme después de aplicar preferencias y cuotas. Cada página admite hasta tres
funciones por organizador y una por agrupación; los excedentes se difieren sin
repetirlos ni descartarlos del recorrido. Por ello puede haber páginas menores al
`page_size` solicitado.

`DiscoverySnapshot` conserva durante el recorrido el orden de UUID y los filtros, con
caducidad de 15 minutos. El cursor está firmado y, en una sesión personal, sólo la cuenta
propietaria puede usarlo. Cada página vuelve a comprobar publicación, ancestros, filtros
y elegibilidad temporal. Una retirada deja un hueco; no mueve otros resultados hacia
páginas ya leídas. `count` es el tamaño inicial de la muestra, no un total en tiempo real.
Para cambiar filtros se inicia otro recorrido. Guardar o borrar gustos invalida los
recorridos personales anteriores. Una respuesta personalizada nunca se guarda en una
caché pública.

`/me/preferences/` permite consultar/exportar, corregir, desactivar y borrar únicamente
los gustos propios mediante sesión y CSRF. No acepta IDs de otra cuenta ni publica
preferencias en el catálogo. El feed puede reforzar intereses existentes; los límites
de diversidad, la fracción de exploración y la opción aleatoria permiten ampliar el
recorrido, sin afirmar que eliminen todos los sesgos de cobertura.

Los snapshots caducados dejan de ser utilizables a los 15 minutos. La creación de
recorridos limpia lotes de vencidos; programar además `manage.py purge_discovery_snapshots`
cada 15 minutos para su borrado físico incluso sin tráfico. Este trabajo no crea cron
ni unidades systemd. Las preferencias se conservan hasta que su titular las borra o
se elimina su cuenta, y no se envían a Luna ni a servicios externos.


## Campos mínimos y mapeo (#5)

| Datos de Radar | Validación | Salida Schema.org |
| --- | --- | --- |
| `id`, `slug` | UUID persistente y ruta única | `@id` y `url` canónica |
| `title`, `description`, `summary` | Texto público revisado | `name`, `description`; resumen en `WebPage.abstract` |
| `starts_at`, `ends_at`, `time_zone` | Instantes conscientes e IANA; fin posterior | `startDate`, `endDate` con offset del evento |
| `place`, `online_url`, `attendance_mode` | Sede para presencial/híbrido; URL para virtual/híbrido | `Place`, `VirtualLocation`, `eventAttendanceMode` |
| `organizer`, `external_organizer_name`, `publisher` | Responsables reales, atribución separada | `organizer`; `WebPage.publisher` sólo verificada |
| `source_url`, `description_license` | Fuente y permiso/licencia explícitos | `subjectOf`; licencia de la página de Radar |
| `parent`, `event_kind`, `work`, `performers` | Jerarquía acíclica y contenido artístico público | `superEvent`, `subEvent`, `workPerformed`, `performer` |
| `admission_options` | Precio finito, moneda ASCII y estado acotado | Una `Offer` por tarifa |
| `accessibility`, `language_code` | Información pública verificada | Descripción e `inLanguage` cuando consta |
| Estados y cambios de fecha | Independientes de publicación/visibilidad | `eventStatus`, `previousStartDate` en reprogramaciones |

Las fechas anteriores de una función reprogramada se muestran también en la ficha HTML;
no quedan sólo en JSON-LD. Las pruebas de eventos complejos construyen un festival multisede,
gira con París/Tokio, obra y producción de dos partes, programa interno, serie semanal,
reprogramación y dos tarifas independientes. Son fixtures ficticios de prueba con dominios
`.test`; no anuncian programación real. El [ejemplo JSON-LD](examples/complex-event.jsonld)
muestra ese mapeo con datos explícitamente ficticios, sin insertarlos en ninguna base.
