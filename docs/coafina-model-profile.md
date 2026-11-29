# Perfil de eventos complejos: auditoría CoAfina y decisiones pendientes

Fecha de revisión: 29 de noviembre de 2026. Estado: propuesta de perfil; las ampliaciones descritas no están implementadas. La auditoría sólo incorpora este documento; no modifica modelos, API ni datos. No se importó programación de los ejemplos ni se publicó nada en servicios externos.

El propietario decidió expresamente dejar las ampliaciones de #25–#29 para la **siguiente
etapa**. Esta entrega se concentra en #23–#24, la fuente cultural Luna y los tres métodos de
intercambio. La omisión documental de `same_as` sí se corrige sin ampliar modelos.

## Fuentes y método

- **D**: [Eventos complejos: tipología, ejemplos y modelación en Radar cultural](https://docs.google.com/document/d/1h-gMFPfUiyDmSqYFXkrCX_I8UxDxNelgPAw6kRiWZ0Y/edit), versión preliminar octubre/noviembre 2026, modificada 25-11-2026. Leído íntegro mediante Google Docs; exportación PDF y revisión visual de figuras 1, 5, 7, 8, 9 y 10. El PDF exportado tiene 34 páginas.
- **P**: [Modeling Performing Arts Events, v1.0, 17-07-2025](https://drive.google.com/file/d/1HWEnT5_nAkAE_h8rOE7mug2F3vyuK6qi/view), Open Event Data Working Group/CAPACOA. Leído íntegro; revisión visual de figuras 2, 3, 4, 9 y 10. Tiene 23 páginas.
- **S**: [vocabulario oficial actual de Schema.org](https://schema.org/version/latest/schemaorg-current-https.jsonld), descargado y analizado como JSON-LD; páginas oficiales Event, ExhibitionEvent, PerformingArtsEvent, Schedule, OpeningHoursSpecification, genre y Museum.
- Código observado: `backend/apps/events/models.py`, `services/semantic.py`, `test_complex_events.py`, `catalog/models.py`, `catalog/services/wikidata.py`, `api/contribution_views.py`, `api/serializers.py`, `backend/openapi.yaml`, `docs/architecture-events.md`, `docs/examples/complex-event.jsonld`, `docs/artsdata-100-test.md`. Issues existentes [#5](https://github.com/Radar-Cultural/radar-community/issues/5), [#15](https://github.com/Radar-Cultural/radar-community/issues/15) y [#17](https://github.com/Radar-Cultural/radar-community/issues/17) contrastadas con sus criterios de aceptación.

**MUST/SHOULD/COULD son prioridades propuestas para el perfil Radar, no palabras normativas que estos documentos hayan definido.** D es preliminar; sus secciones 5 (ferias), 6 (conferencias) y 7 (cursos) están vacías. Su tabla de `curator` no define tipo ni descripción. D §9 y P §7 piden construir un perfil de aplicación: todavía no proporcionan una tabla normativa de cardinalidades o campos obligatorios. No es legítimo declarar conformidad completa o inventar obligaciones en su nombre.

MUST = necesario para afirmar que se soporta el caso concreto o para no fabricar hechos. SHOULD = mejora recomendada para una implementación de referencia interoperable. COULD = ampliación patrimonial/editorial opcional, condicionada a casos y datos reales. Las prioridades describen trabajo pendiente; no cambian por sí mismas el contrato ni los permisos de la plataforma.

## Resultado

El alcance mínimo ya implementado de #15 cubre agrupaciones, funciones individuales, multisedes y zonas IANA, entradas por función, programación interna simple, reprogramación e identidades verificadas. **No equivale al modelo completo D/P.** Las brechas mayores son exposiciones visitables (fechas sin hora y horarios), obra/producción/adaptación/repertorio, pertenencias simultáneas y perfil formal de interoperabilidad. No hace falta desplegar una ontología bibliográfica completa para resolverlas: D §9 recomienda mantener sencilla la captura de calendario y delegar detalles patrimoniales a enlaces de autoridad.

## Matriz completa de capacidades de las referencias

| Caso/requisito de la referencia | Estado observado | Brecha y nivel propuesto |
| --- | --- | --- |
| Función con identidad propia, horario, sede y entradas (P §3.2/§3.3) | Cubierto: Event occurrence, UUID, URL, API, iCalendar, ofertas por función. | Mantener. No requiere nuevo modelo. |
| Serie/producción/gira con funciones en sedes o momentos diferentes (P §3.3.2, D §3) | Cubierto en forma básica por Event series + parent y datos completos por función. | SHOULD distinguir sus facetas semánticas; hoy todas se exportan como EventSeries. |
| Festival estable, edición y actuaciones (P §5, figs. 8-10) | Jerarquía representable con series/festival/occurrence. | SHOULD distinguir serie estable de ediciones y permitir tipado múltiple Festival + EventSeries. KIND_FESTIVAL hoy emite sólo Festival y exige starts_at como toda fila. |
| Temporada-programa frente a temporada-período (D §2, figs. 1-3) | La primera puede ser EventSeries. | COULD enlazar período/QID con relación explícita; no falsear un período como evento ni inventar geographic scope (propuesta ausente). |
| Función incluida simultáneamente en producción/gira y festival/temporada (P §2/§7) | Un único parent; árbol de máximo cuatro niveles. | SHOULD permitir relaciones tipadas múltiples sin duplicar la función. Definir autoridad de retirada y aciclicidad; no basta eliminar el límite de profundidad. |
| Obra original, traducción/versión, adaptación, producción, serie local y función (P figs. 2-3) | CreativeWork simple + Event.work único y Event.parent. Puede vincularse una función a una obra, pero no expresarse las relaciones entre obras ni el vínculo explícito de una producción con su faceta creativa. | SHOULD relaciones isBasedOn/translationOfWork y obra de producción opcional; COULD niveles WEMI completos. No imponer W/E/M/I separados a cada usuario. |
| Producción con partes de obras diferentes; reparto por parte (P §3.3.3 fig. 4) | Los hijos Event sirven para funciones; EventScheduleItem sólo título/hora. CreativeWork no tiene partes. | SHOULD relaciones hasPart/isPartOf entre obras, varias obras por evento y créditos por contexto. El test actual de dos partes en París/Tokio no verifica este caso del PDF. |
| Repertorio de varias obras en una actuación (P fig. 9: Ella Fitzgerald) | Event.work FK permite sólo una. | SHOULD relación ordenada de obras con procedencia; conservar compatibilidad del campo work heredado. Un setlist completo es COULD. |
| Intérpretes individuales/grupos (P figs. 9-10) | Cubierto con Performer many-to-many y sameAs revisado. | SHOULD créditos diferenciados (autoría, dirección, composición, coreografía, curaduría) donde exista fuente. No usar performer para todos esos roles ni confundirse con EventContributor, que es permiso de edición. |
| Exposición temporal/permanente visitable, no audiencia sincronizada (D §4, figs. 7-8; P §3.2) | Se almacena como occurrence Event genérico. DateTime obligatorio; sin ExhibitionEvent ni horarios de visita/apertura. | MUST para afirmar soporte de exposiciones: faceta de visita, precisión Date frente DateTime, horarios de recinto y excepciones o Schedule. ends_at nulo ya permite fin desconocido, pero no debe confundirse con infinito ni abrir 24 horas. |
| Exposición itinerante y exposiciones recurrentes con ediciones (D figs. 9-10) | Parent puede representar sus estaciones/ediciones. | SHOULD distinguir una misma obra curatorial itinerante de ediciones diferentes agrupadas bajo un nombre. No deducir que una serie anual es la misma obra. |
| Exposición con inauguración, visita guiada, coloquio o clausura (D §4) | Las actividades pueden ser funciones hijas si el padre es series/festival; occurrence no puede tener hijos. | MUST definir contenedor semántico de exposición con actividades y sus horarios independientes; SHOULD relación que no obligue a cambiar la exposición a una serie genérica y perder ExhibitionEvent. |
| Horarios del museo frente a tienda/biblioteca/salas, cierres y excepciones (D §4.2) | Place carece de horarios; EventScheduleItem no es schema:Schedule ni OpeningHoursSpecification. | MUST para consultas de visita fiable; no heredar horarios de un espacio ajeno por cercanía. openingHoursSpecification en Place; eventSchedule en Event cuando corresponda, con reglas de exportación y calendario acordes. |
| Datos parciales y suministro incremental (P §7; D §9) | Borrador privado existe, pero Event y EventDraftInput requieren horario/título/resumen/descripción completos. Propuestas de sitio preservan payload/revisión por fuente. | SHOULD staging/importación parcial sin inventar horas/recinto/admisión, estados de completitud y reglas explícitas de conciliación entre niveles. Datos incompletos no se publican automáticamente. |
| Propagación de atributos obra → producción → funciones (P §7) | ADR actual decide no heredar implícitamente horario/sede/entradas; cada función tiene datos completos. | Decisión segura existente, no defecto. SHOULD ampliar el perfil para cada atributo artístico y conservar origen/override cuando se reutilice. No propagar estados/fechas sin decisión. |
| Diferentes granularidades, agrupaciones y fuentes para el mismo hecho (P §7) | Una jerarquía canónica; UUID, source_url, external identities y recibos de integración. No modelo general de afirmaciones por fuente ni conciliación estructural de series. | SHOULD conservar procedencia y equivalencia/parte-de por tipo, deduplicación revisada, conflicto sin sobreescritura silenciosa y retiradas trazables. No confundir origen de importación con equivalencia exacta Wikidata. |
| Tipología y géneros controlados, tipado múltiple (P §6.3/§7) | event_kind sólo occurrence/series/festival; categorías salen como keywords. Category.schema_type no se usa en semantic.py; no género con URI. | SHOULD perfil de tipos y vocabularios permitidos, distinguiendo forma estructural, disciplina y género. DanceEvent significa danza social, no ballet; no inferirlo del nombre de categoría. |
| Wikidata como autoridad, no catálogo completo de cada función (D §1/§9; P §3.4/§5.3) | Cubierto parcialmente: búsqueda con límites, confirmación humana, QID y sameAs, auditoría/desvinculación. | SHOULD prueba de utilidad concreta de enriquecimiento y mapeo tipado P361/P179/P2348; COULD colaboración de curación en Wikidata. No OAuth/escritura automática en esta fase. |
| Aplicación mínima, campos/cardinalidades, falsos amigos y reparto Radar/Wikidata/terceros (D §9; P §7) | Docs contienen mínimo y mapeo; falta perfil por clase y matriz completa de correspondencias y límites. | MUST para afirmar implementación de referencia: perfil versionado con obligatorio/recomendado/opcional, cardinalidad, precisión, procedencia, fuente de autoridad, extensiones y errores esperados. |
| Ferias/congresos/cursos (D §§5-7 y anexo) | Series/funciones/tarifas/programa pueden cubrir parte de los ejemplos. | SHOULD escenarios backend verificables con fuentes; COULD Course/CourseInstance u otros tipos si hay necesidad demostrada. No afirmar que las secciones vacías exigen ya un modelo específico. |
| Pruebas con ejemplos concretos y claridad sobre datos desconocidos (D §9/anexo) | Fixtures actuales ficticios correctamente rotulados; el ejemplo JSON-LD es ficticio y no inserta datos. | MUST evidencia real documentada para reclamar cobertura D, conservando fixtures sintéticos de abuso/concurrencia. No publicar programas del borrador que tienen fechas/acceso por completar. |

## Estado actual del vocabulario (S, consultado 29-11-2026)

- **PerformingArtsEvent existe**, con `schema:isPartOf = https://pending.schema.org`. La página oficial lo sitúa en el área new. El PDF de 2025 no refleja esta evolución. Su uso sería una decisión explícita del perfil; no decir que es inexistente, ni presentarlo como término core consolidado.
- PerformanceWork, ExhibitionWork, CuratorialWork y curator **no están** en el JSON-LD oficial consultado. No emitir esos nombres bajo el namespace de Schema.org como si ya existieran. CreativeWork es el fallback honesto; una extensión propia necesitaría URI, contrato y política de compatibilidad.
- Event, EventSeries, Festival, ExhibitionEvent, CreativeWork, hasPart, isPartOf, isBasedOn, translationOfWork y workFeatured son vías existentes para varios de los casos. No convertir objetos expuestos en `workPerformed` cuando corresponde `workFeatured`.
- `openingHoursSpecification` tiene dominio Place; `eventSchedule` tiene dominio Event/rango Schedule. Schema.org indica que un Event con eventSchedule no debería también llevar startDate/endDate en el mismo nodo: fechas del período deben ir en Schedule. El exporter actual siempre emite startDate; añadir eventSchedule sin rediseñar esa regla produciría ambigüedad.
- `genre` tiene dominios CreativeWork, MusicGroup y BroadcastChannel, **no Event**. El consejo de P de usarlo sobre PerformingArtsEvent necesita resolución de perfil y contraste con la versión actual; no copiarlo literalmente a Event genérico. `additionalType` y keywords no significan lo mismo que un género.
- D ya reconoce desacuerdos de modelado de museo/exposición entre Wikidata y Schema.org. Un museo como edificio/recinto y su organización operadora necesitan identidades distintas cuando proceda.
- **Error concreto de la referencia**: P fig. 10 rotula `setlist (P7937)*`, pero la [propiedad oficial P7937](https://www.wikidata.org/wiki/Property:P7937) es *form of creative work*. No copiar ese identificador como repertorio ni mapear automáticamente `workPerformed` hacia él. La propia P §3.4 advierte que no hay una propiedad genérica estable equivalente a `workPerformed` para eventos simples en Wikidata; el perfil debe documentar el límite.

Las huellas SHA-256 de los snapshots consultados permiten reconocer exactamente el material de la revisión; no implican que se distribuya una copia ni que se haya recibido permiso de reutilización:

| Material | Revisión y huella |
| --- | --- |
| D, exportación PDF de Google Docs | Modificado `2026-11-25T19:27:03.210Z`; `418293c6c843aee7ac834797ca5f666e66e5091db49d8c808359d13ba8db75dd` |
| P, PDF v1.0 original | Modificado `2025-07-17T12:37:38.901Z`; `8c4dcbfb6d38b1aab2a9033b7b5531f2d8b16f69cfb5bf621ecc4f1db919229a` |
| S, JSON-LD oficial descargado | Consultado 29-11-2026; páginas HTML oficiales identifican V30.1, 16-09-2026; `0a4b8c4c910fc831ec8695196510973390906a5ee34dc6b862dfec4d21a12f74` |

## Ejemplos reales y qué se pudo verificar

1. **El México antiguo. Salas de Arte Prehispánico**, Museo Amparo: [fuente oficial](https://museoamparo.com/colecciones/1-el-mexico-antiguo-salas-de-arte-prehispanico) confirma exposición permanente. La página no proporciona fecha original de apertura; no completarla con la fecha de importación ni medianoche. Demuestra precisión/fecha desconocida y horarios del lugar.
2. **El hogar que habito. Obras de la Colección FEMSA**, Museo Amparo: [fuente oficial](https://museoamparo.com/exposiciones/piezas/316/el-hogar-que-habito-obras-de-la-coleccion-femsa) confirma 26-09-2026 a 25-01-2027, sin hora de inauguración en ese encabezado. Demuestra período de exposición distinto de una cita a una hora exacta.
3. [Planea tu visita, Museo Amparo](https://museoamparo.com/visita) confirma horario de museo miércoles a lunes 10:00-18:00, martes cerrado; biblioteca con domingo también cerrado, y Noches de Museos sólo según programación. También distingue precio general y gratuidad por condiciones. No asumir que todas esas reglas corresponden automáticamente a cada taller o exposición. Las páginas tienen derechos/licencias propios; estas verificaciones no autorizan copiar textos o imágenes.
4. P fig. 3 documenta **Orpheus / S'abreuver des volcans** y enlaza el [ejemplo de Artsdata](https://github.com/culturecreates/artsdata-data-model/discussions/133#discussioncomment-12517144), leído como fuente primaria del modelo. Sirve para producción, gira/serie local y funciones sin forzar la misma identidad.
5. P fig. 9 documenta concierto de **Ella Fitzgerald en Montreux, 1969**, varios intérpretes y varias obras. El enlace de EPFL usa application/xhtml+xml y el lector web no pudo extraerlo; tratar los datos como ejemplo del PDF, no como verificación independiente de programación. D figs. 9-10 dan Now Dig This y Royal Academy Summer Exhibition como casos de itinerancia/ediciones; no se verificaron sus calendarios fuera del documento.
6. D enumera Cada quien su vida, temporadas BUAP, el coloquio Imágenes, medios y sociedad y talleres. Muchos enlaces son Facebook/Instagram y hay acceso, horarios o año por completar. El propio D dice que falta fuente adecuada del ciclo de música de cámara; el endpoint CCU devolvió 502. Son candidatos a validación documental, **no fixtures reales completos listos para importación**.

## Perfil de campos: contrato actual y decisiones que faltan

Esta tabla describe el backend observado. Sus cardinalidades no se atribuyen al documento D. En las propuestas posteriores, **MUST** deberá significar una obligación definida por clase y por estado de publicación, no «todos los campos en todos los formularios».

| Campo/entidad | Regla actual | Decisión abierta del perfil ampliado |
| --- | --- | --- |
| Identidad canónica | UUID y slug del Event; una ficha/UID por función. | Conservar UUID al ampliar modelos y precisar identidad de obras/producciones/ediciones; QID no sustituye UUID. |
| Título, resumen, descripción | Event los exige; texto revisado y licencia/permiso registrados. | Distinguir descripción de la obra y de la función; qué contenido se guarda localmente y cuál se enlaza. No copiar textos por tener fuente o QID. |
| Fuente | Event.source_url obligatoria; la correspondencia externa tiene su fuente de verificación. | Procedencia de relaciones/valores y fuentes con niveles de precisión incompatibles; fecha de consulta y licencia del contenido. |
| Inicio y fin | Un starts_at DateTime obligatorio, ends_at DateTime opcional en cada Event, incluidas agrupaciones. Entradas API exigen Z u offset. | Date frente DateTime; apertura desconocida de exposición permanente; período de serie estable; datos privados incompletos; fin abierto no equivale a infinitud. |
| Zona horaria | IANA obligatoria al publicar nuevos eventos; legados pueden carecer de una comprobada. | Zona de horarios de visita y excepciones; agregaciones geográficas con varias zonas no deben inventar una única hora local compartida. |
| Sede/modalidad | Una Place y/o un enlace virtual por función según modalidad. La agrupación no necesita sede. | Horarios por recinto/sala y exposición; varias estaciones de una gira son funciones con identidad propia, no varias direcciones de un único instante. |
| Agrupación | Un parent por Event; máximo cuatro niveles; no ciclos ni padre occurrence. | Relaciones múltiples tipadas; serie estable/edición, gira/temporada/producción; reglas de visibilidad y autoridad al retirar cada vínculo. |
| Obra | Cero o una CreativeWork por Event; sólo se expone si is_public. | Varias obras/repertorio, partes, adaptación/traducción, obra curatorial y faceta creativa de producción; roles y orden opcionales. |
| Intérpretes | Cero o varios Performer, Person o PerformingGroup; sólo los públicos. | Créditos por obra/parte/función y distinción entre intérprete y creador; cupos, selección y propuesta moderada vía API. |
| Programa interno | Cero o varias actividades con título/horario/posición; no sede/entrada/estado propios. | Mantenerlo para detalles simples; una función independiente usa Event; una parte intelectual usa relación de obra. No equiparar este programa a Schedule. |
| Organizador y publicador | Cero o una OrganizationProfile organizadora, con nombre externo como alternativa; publisher opcional y separado. | Coorganización si se justifica; atribución de obra y responsabilidad editorial no deben confundirse. |
| Entradas | free o paid; paid requiere hasta 20 tarifas con nombre/precio/moneda, disponibilidad y URL opcionales. | Condiciones verificadas de gratuidad por día/público, vigencias, abonos si se justifican. El perfil debe distinguir «admisión desconocida» de gratis; no inferir venta por fecha de publicación. |
| Accesibilidad e idioma | Texto de accesibilidad opcional y etiqueta de idioma verificada opcional. | Qué datos estructurados son útiles en Radar y cuáles conviene enlazar a proveedores; no recoger condiciones médicas de asistentes ni aplicar accessibilitySummary de CreativeWork a Event. |
| Enlace externo | Una identidad verificada por destino y tantas candidatas como se revisen; los enlaces no verificados no son sameAs. | Relación exacta frente tema/parte/versión; caducidad de comprobaciones y correcciones entre catálogos. |
| Imágenes y derechos | Opcionales. Sólo se abren imágenes habilitadas con licencia reutilizable y créditos/fuente. | No abrir imágenes de la referencia, Commons o un organizador por inferencia; mantener derechos separados de hechos y descripciones. |

Al comenzar la auditoría, el contrato de lectura devolvía `same_as` de CreativeWork y de intérpretes
sin enumerarlo en sus esquemas OpenAPI. Era una omisión documental en objetos permisivos, no
una prueba de fallo por propiedades adicionales. Esta entrega ya incorpora esos campos al
contrato; las equivalencias siguen limitadas a enlaces verificados editorialmente.

El mínimo actual se explica en [architecture-events.md](architecture-events.md), mientras [openapi.yaml](../backend/openapi.yaml) sigue siendo el contrato autoritativo. Esta auditoría no lo amplía. El ingreso por EventDraftInput no ofrece obra, intérpretes ni programa: su existencia en modelos/Admin y salida pública no significa que un cliente ya pueda enviarlos por API.

## Roles: contenido cultural, responsabilidad editorial y cuentas

| Rol o entidad | Dónde vive y qué significa | Qué no debe confundirse |
| --- | --- | --- |
| Persona usuaria de Radar | Cuenta privada con sesión, membresías y preferencias. | No es una entidad pública Wikidata ni un Performer por registrarse. No se exporta identidad o gustos personales. |
| Difusor/aportante de fuente | Contribución pública documentada con responsabilidad sobre exactitud y derechos; revisión antes de publicar. | Difundir una fuente no demuestra representación del organizador o control del recinto. |
| Organizador cultural | Identidad de la entidad que organiza el evento; puede tener autoridad externa verificada. | No implica ser el publicador de Radar, operar el museo ni ser autor de la obra. |
| Organización publicadora | Publisher de la ficha; su equipo gestiona borradores según membresías y permisos por objeto. | La identidad cultural de la organización no concede privilegios de cuenta a cualquiera que cite su QID. |
| Administrador/editor/revisor | Capacidad privada de cuenta/membresía, publicación y revisión según permisos actuales. | EventContributor describe colaboración editorial, no autoría ni intérpretes de un espectáculo. |
| Artista, compañía o autor | Entidad cultural pública, hoy Performer y/o CreativeWork con referencia externa revisada. | Participar artísticamente no concede acceso de escritura ni requiere tener cuenta Radar. |
| Compositor, director, coreógrafo, curador | Créditos culturales propuestos por obra/parte/producción/función, cuando la fuente los acredite. | No atribuirlos automáticamente al organizador/publicador ni crear schema:curator inexistente. |
| Recinto/museo y organización operadora | Place describe el lugar; OrganizationProfile describe la organización. | Mismo nombre o dominio no garantiza identidad exacta entre edificio, institución y colección. |

El flujo futuro seguiría siendo fuente/propuesta → validación de estructura y procedencia → revisión humana → publicación del catálogo canónico → distribución a clientes. Las obras y agentes podrán referenciarse sin duplicar sus datos patrimoniales en cada función. Los clientes de organizaciones sólo accederán a lo autorizado para su organización; una equivalencia LOD no modifica scopes, consentimientos o moderación.

## Schema.org, Wikidata, LOD y SPARQL

**Schema.org** aporta un vocabulario para describir entidades y relaciones. **JSON-LD** es una forma de serializar datos enlazados usando JSON; **RDF** es el modelo de grafo de entidades/propiedades/valores. **Linked Open Data** añade publicación abierta y enlaces reutilizables, con licencias válidas: usar JSON-LD no otorga una licencia abierta a fotografías o textos. **Wikidata** es una base colaborativa con ítems QID, afirmaciones, calificadores y referencias; no es un proveedor universal de cada función del calendario. **SPARQL** es un lenguaje de consulta sobre grafos RDF; no es otra ontología ni reemplaza PostgreSQL.

| Necesidad | Schema.org / salida Radar | Wikidata / estado de integración |
| --- | --- | --- |
| Anunciar funciones, entradas y sedes | Event y subtipos, offers, Place, horarios y URL canónica. | Las funciones simples no suelen estar descritas de forma exhaustiva; la ausencia de QID no impide un evento de Radar. |
| Festival y edición | superEvent/subEvent para relaciones entre eventos; tipado múltiple es decisión pendiente. | [P361 part of](https://www.wikidata.org/wiki/Property:P361) y [P179 part of the series](https://www.wikidata.org/wiki/Property:P179) distinguen relaciones que no se deben colapsar por nombre. |
| Temporada como período | EventSeries sirve para un programa concreto, no acredita un concepto temporal general. | [P2348 time period](https://www.wikidata.org/wiki/Property:P2348) permite otra relación. Su uso exige identificar la entidad de período adecuada. |
| Obra interpretada o expuesta | workPerformed/workFeatured y CreativeWork; relaciones de obras pendientes en Radar. | P señala falta de un equivalente genérico para workPerformed; no inventar mapeo a P7937 ni una equivalencia de entidad por semejanza temática. |
| Identidad entre catálogos | sameAs sólo cuando es la misma entidad, con fuente y verificación. | El backend ya busca candidatos por API, solicita revisión y permite desvincular; no importa automáticamente sus afirmaciones. |
| Detalle patrimonial multilingüe | Conservar lo necesario para la agenda y enlazar la autoridad, según D §9. | Posible enriquecimiento revisado de obras/agentes/lugares; no copiar indiscriminadamente fichas, imágenes o personas. |
| Cuenta, gustos y difusión | Permanecen en Radar; la integración cultural no cambia el algoritmo de descubrimiento. | No se comparten preferencias, asistencia, cuentas, tokens o datos de contacto privados con Wikidata. |

**SPARQL no está integrado en el backend actual.** La búsqueda editorial usa las operaciones wbsearchentities/wbgetentities de la API de Wikidata. Una prueba de concepto opcional podría consultar relaciones de un QID ya verificado, comparar utilidad y calidad con la API, guardar procedencia y someter cambios a revisión. La [documentación oficial del servicio de consulta](https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service) explica su acceso; no se ha ejecutado esta prueba ni se ha configurado un endpoint público de consultas arbitrarias.

Ejemplo ilustrativo, **no ejecutado**, acotado al festival Montreux del PDF y cuatro relaciones directas:

```sparql
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wikibase: <http://wikiba.se/ontology#>
PREFIX bd: <http://www.bigdata.com/rdf#>

SELECT ?entity ?property ?related ?relatedLabel WHERE {
  VALUES ?entity { wd:Q669118 }
  VALUES ?property { wdt:P31 wdt:P361 wdt:P179 wdt:P2348 }
  ?entity ?property ?related .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "es,en". }
}
LIMIT 25
```

Las propiedades directas del ejemplo no incluyen las referencias, calificadores o rangos de todas las afirmaciones. Un enriquecimiento con valor editorial deberá decidir cómo preservarlos y gestionar resultados ausentes o contradictorios. Una futura implementación utilizaría consultas preparadas, host fijo, límites, timeout, caché y degradación segura; no consultaría el grafo remoto en cada carga de agenda. La indisponibilidad del proveedor no debería interrumpir las lecturas del catálogo local. Un resultado SPARQL nunca constituye por sí solo aprobación de identidad o permiso de publicación.

## Entregas propuestas y condiciones para avanzar

1. **Perfil y evidencia (MUST para declarar conformidad completa)**: decidir alcance por clase, campos/cardinalidad, precisión, fuentes, vocabularios y límites; recopilar ejemplos reales con valores desconocidos explícitos. Separar lo que cubren #5/#15/#17 de ampliaciones nuevas.
2. **Exposiciones/precisión temporal (MUST para afirmar soporte de ese caso)**: ExhibitionEvent, Date frente DateTime, inicio desconocido privado y fin abierto; efecto sobre agenda/calendario. No abrir publicación de fichas incompletas por inferencia.
3. **Horarios de visita/apertura (MUST para recomendar una visita fiable)**: Place, sala/servicio/exposición, vigencias y excepciones; Schedule sólo donde corresponda. Decidir semántica antes de migraciones.
4. **Obras, partes y repertorio (SHOULD)**: múltiples obras, adaptación, traducción, partes y créditos con procedencia, conservando compatibilidad del work existente. WEMI completo y setlist patrimonial son COULD.
5. **Relaciones y facetas de agrupación (SHOULD)**: gira/festival/temporada simultáneos, edición/serie, autoridad de retirada y tipado semántico revisado; evitar duplicar una función para resolver pertenencias.
6. **Captura e integración progresiva (SHOULD)**: completar contratos moderados de ingreso artístico, staging parcial y conciliación de fuentes; prueba de utilidad de Wikidata/SPARQL sólo cuando haya datos disponibles y un caso justificado.

Antes de cada entrega funcional: issue y decisión de arquitectura con alcance/errores/roles explícitos; OpenAPI antes de código; compatibilidad del UUID y clientes; migraciones aditivas probadas desde vacío y filas existentes; pruebas de permisos, fuente, ciclos, concurrencia, retiradas, precisión y no filtración. Los criterios deben medir pérdidas reales del modelo vigente y el comportamiento final, sin declarar una integración terminada por incluir un enlace, un flag o un ejemplo de contrato.

No se necesita trasladar todo FRBR/LRMoo, ISBN, personajes, grabaciones, archivos o ejemplares a una agenda. D pide captura sencilla y P permite confluir niveles. Las secciones vacías de ferias/congresos/cursos tampoco autorizan deducir un modelo obligatorio Course/CourseInstance. OLE/Hinto, imágenes Commons y escritura automática en Wikidata requieren alcance, derechos y contratos propios.

Se mantienen las decisiones de UUID canónico, moderación, permisos por objeto, Event.objects.public(), no herencia implícita de sede/horario/entradas y banderas legales cerradas por defecto. Esta auditoría no modifica código, banderas o bases. La comprobación realizada fue documental y de lectura de fuentes/código; no demuestra UI, producción o Cloudflare ni conformidad total de los escenarios futuros.
