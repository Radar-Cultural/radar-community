# Guion principal: 4 minutos 40 segundos

Referencia: [Reto 09, documento de CoAfina](https://docs.google.com/document/d/1nytJc74GONRhOlhO1-fYRsCDfhlTR9vfsYsuAuayhDQ/edit),
leído completo, incluidas sus condiciones DEBE/DEBERÍA/PUEDE. El reto permite
simular páginas de terceros. Esta demostración usa un anfitrión local rotulado,
la plataforma pública test y fuentes culturales reales; no simula eventos reales.

Antes de empezar, abrir cuatro pestañas: sitio local, ficha/JSON-LD del evento,
RDF y query.wikidata.org. Desde la raíz del repositorio, iniciar `python -m http.server 8877 --bind 127.0.0.1 --directory docs/examples/partner-site`.
Servidor local y comando de extracción preparados en
terminal; no mostrar contraseñas, variables de conexión ni datos privados del Admin.

| Tiempo | Acción visible | Qué decir |
| --- | --- | --- |
| 0:00–0:20 | Abrir `http://127.0.0.1:8877/` y señalar su rótulo de demostración y la dirección distinta. | «Radar conecta agendas con datos revisados. Este sitio local simula un tercero y muestra datos culturales reales publicados en la instancia de test. No es un sitio oficial de la sede.» |
| 0:20–1:00 | Mostrar el iframe, abrir un enlace de la agenda y la alternativa sin JavaScript. | «El primer método es el widget. El anfitrión incorpora una vista pública; consulta Radar en origen y no mantiene otra base. La ventana temporal puede dejarlo vacío y eso no significa que debamos borrar eventos.» |
| 1:00–1:50 | Bajar a la ficha Celine, inspeccionar `itemscope`, `itemtype`, `itemprop`, fecha, lugar y tarifa CAD; ejecutar el parser sin SQL. | «El segundo método son microdatos en el contenido visible. No estamos llamando microdatos al JSON-LD: aquí el texto tiene atributos HTML. El parser real extrae un evento y conserva UUID, Canadá, CAD y zona America/Montreal. Esta prueba no ejecuta SQL ni publica otra ficha.» |
| 1:50–2:30 | Descargar/abrir `event.jsonld`, `event.rdf` y `dataset-metadata.json`; mostrar el archivo paginado vivo y `hydra:next`. | «El tercer método son archivos estructurados. Podemos verificar fuente, derechos por campo, formato, tamaño y hash. El texto de esta ficha está declarado CC0; no incluimos imágenes. Un archivo es una copia fechada y una página no es un catálogo completo ni una retirada.» |
| 2:30–3:30 | Abrir JSON-LD público vivo y buscar `location.sameAs`; abrir RDF y Q3360900. | «Éste ya es un enlace real: la sede Palais Montcalm está reconciliada con Wikidata Q3360900. Se compararon nombre, dirección, país y coordenadas, y el servicio editorial registró la decisión. No es Q97102508, que es la organización operadora. El mismo identificador aparece en JSON-LD y RDF sin cambiar la programación.» |
| 3:30–4:05 | Pegar `examples/partner-site/wikidata-demo.rq` en query.wikidata.org y ejecutarlo. | «SPARQL consulta las relaciones: la universidad BUAP, el Museo Amparo, la obra Hamlet y esta sede. Nuestra ejecución obtuvo seis filas de cuatro entidades porque una puede tener varios tipos. Consultar una entidad no significa que ya la hayamos aplicado en Radar; sólo Palais Montcalm se concilió aquí.» |
| 4:05–4:40 | Volver a las tres secciones y cerrar con comparación y alcance. | «El widget reduce duplicación, pero depende del origen. HTML mantiene contexto legible y requiere un parser cuidadoso. Los archivos facilitan lotes y auditoría, pero necesitan actualización y revisión. Schema.org describe el evento y sus ofertas; Wikidata conecta identidades culturales. Los permisos y las retiradas siguen siendo editoriales. Las ampliaciones de exposiciones, horarios, obras y pertenencias múltiples están en #25–#29 para la siguiente etapa.» |

## URLs públicas exactas

- Ficha real: <https://test.radarcultural.mx/backend/eventos/celebrating-celine-a-new-day-ebdd0fba/>
- JSON-LD vivo: <https://test.radarcultural.mx/backend/api/v1/events/celebrating-celine-a-new-day-ebdd0fba/schema/>
- RDF vivo: <https://test.radarcultural.mx/backend/api/v1/events/celebrating-celine-a-new-day-ebdd0fba/schema.rdf>
- Archivo paginado: <https://test.radarcultural.mx/backend/api/v1/exports/events.jsonld?page_size=5>
- Sede: <https://www.wikidata.org/wiki/Q3360900>
- Fuente oficial de la sede: <https://www.palaismontcalm.ca/joindre/>
- Consulta: <https://query.wikidata.org/>

## Anexo técnico: ampliar a 6–8 minutos

### 1. Qué significa cada identificador

- `ebdd0fba-ffb6-572e-8943-9cf64c47670d`: UUID del evento de Radar, conservado en las representaciones.
- `3a758621-dcde-511a-98c4-a3bcf69d3400`: UUID de la sede en Radar.
- `Q3360900`: identidad compartida de la sede/edificio; no sustituye el UUID local.
- `Q495032`: BUAP como organización; `Q3328379`: Museo Amparo; `Q41567`: Hamlet como obra dramática. Son entidades distintas de una cuenta de usuario, una exposición concreta o una función fechada.

No asignar Hamlet a este concierto como obra representada. Se usa como ejemplo de
la separación obra/función. Una futura función que realmente represente Hamlet
podrá enlazar la obra revisada; una adaptación o traducción necesita su identidad
correcta y derechos propios.

### 2. Prueba editorial de Wikidata que ya ocurrió

Se ejecutó primero `plan` y después `apply` en test. Las guardas exigen base, origen,
actor y permisos exactos; el servicio consultó Wikidata de verdad, guardó la revisión
con evidencia y publicó sameAs sólo después de esa decisión. El JSON-LD público
posterior y el RDF con `rdf:resource` Q3360900 respondieron 200.

Una sugerencia no es una equivalencia. Una búsqueda por nombre sólo produce
candidatos. No se copian imágenes por encontrar P18 ni se da permiso de publicación
por tener un QID. Tampoco se escribe en Wikidata durante esta demo.

Mostrar el reporte privado sólo con campos técnicos o una captura anonimizada:
`provider_real_request_succeeded`, `actor_authorized`, `after_same_as`,
`rdf_same_as_present`, `event_and_place_content_preserved`. El actor y las notas
privadas no forman parte del catálogo abierto.

### 3. Recopilación versus publicación

Comando ejecutado realmente:

```bash
RADAR_REPOSITORY="$PWD" backend/.venv/bin/python \
  docs/examples/verify_exchange.py
```

Resultado observado: `items=1`, UUID real conservado, `errors=[]`, `warnings=[]`,
`database_sql_executed=false`. El documento no contiene scripts propios: la prueba
usa `document_items(...,'microdata',...)` y `normalize`, con toda consulta SQL
interceptada y rechazada.

Esto demuestra extracción/normalización de datos reales. La CLI editorial completa
requiere fuente autorizada, permisos y revisión antes de publicar. La ingesta real
previa de Luna en test se documenta en `docs/test-release-2026-11-29.md`; la API v1
nueva sin elementos aprobados no se presenta como importación completada.

La publicación del sitio local mantiene las URL canónicas y los derechos de Radar;
no se configura localhost como fuente HTTPS de producción ni se abre CORS. Para
una fuente persistente nueva hacen falta autorización y origen HTTPS reales.

### 4. Comparación de métodos y pérdidas

| Aspecto | Widget | Microdatos HTML | Archivo estructurado |
| --- | --- | --- | --- |
| Dónde se actualiza | Origen Radar | Página fuente; la copia debe refrescarse | Nueva descarga/revisión |
| Qué mantiene el receptor | Vista integrada | Copia de campos extraídos | Copia del lote/página |
| Accesibilidad | Depende del iframe; alternativa servidor | Contenido legible y semántico | Necesita lector o herramienta |
| Riesgo principal | Disponibilidad y filtros temporales | Plantilla/perfil ambiguos y derechos | Obsolescencia, paginación y pérdida de campos |
| Retirada | Se revalida en origen | No inferirla de 404/ausencia | Exigir recibo explícito y revisión |

Un programa interno con varias sesiones conserva sus actividades en API y JSON-LD;
el iCalendar actual de una ocurrencia mantiene su fecha raíz. No afirmar que ICS
conserva toda la programación interna ni que el perfil complejo ampliado está listo.

### 5. Consulta SPARQL literal y resultado observado

Usar `examples/partner-site/wikidata-demo.rq` sin modificar IDs ni inventar resultados. Se comprobó HTTP
200 con seis filas y estas cuatro entidades: Q495032, Q3328379, Q41567 y Q3360900.
Las tres filas de Palais Montcalm corresponden a sus tres declaraciones P31. La
obra Hamlet no adquiere sede o fecha por aparecer junto a una sede en la consulta.

Si el servicio falla en directo, mostrar `wikidata-sparql-results.json` identificado
como la respuesta capturada durante la preparación. No fingir que se acaba de
resolver una consulta ni sustituirla por datos manuales.

### 6. Matriz de evidencia honesta

| Criterio del reto | Evidencia de este paquete | Límite |
| --- | --- | --- |
| DEBE: varios sitios funcionales | Partner local en otro origen + iframe/API públicos de test; fuente cultural real | El anfitrión local es una simulación rotulada; no una alianza ni nuevo despliegue |
| DEBE: widgets | iframe configurado y preview servidor HTTP 200 | La imagen final del navegador se observa al presentarlo |
| DEBE: microdatos | Atributos visibles y extracción/normalización reales, un evento sin SQL | No se creó una nueva revisión persistente en este ensayo |
| DEBE: archivos | JSON-LD/RDF reales, página descargable viva, metadatos/tamaños/hashes | No tratar una página como snapshot global ni señal de retirada |
| DEBERÍA: comparación | Tabla de actualización, copia, acceso y retirada | La fidelidad depende del perfil representado |
| DEBERÍA: complementariedad | SameAs real de la sede; ejemplos organización/museo/obra y separación de funciones | Sólo se aplicó la sede; #25–#29 siguen diferidas |
| PUEDE: SPARQL | Consulta real HTTP 200 y resultado conservado | Wikidata es colaborativo; los resultados pueden cambiar |

No faltan credenciales externas para explicar LOD. El recorrido visual del sitio y widget ya se comprobó en seis tamaños/temas;
durante la presentación se abre de nuevo para observar el catálogo vigente. Para afirmar
una ingesta persistente adicional de estos mismos microdatos hace falta ejecutar
el flujo editorial autorizado; este paquete deja intencionadamente la prueba sin SQL.
