# Wikidata y verificación de Linked Open Data

## Ejemplos reales para conciliar

Verificados en la API de Wikidata el 29 de noviembre de 2026. Son candidatos de ejemplo;
esta entrega no guarda estas cuatro correspondencias automáticamente en Radar.

| Entidad | QID | Aplicación correcta |
| --- | --- | --- |
| Benemérita Universidad Autónoma de Puebla | [Q495032](https://www.wikidata.org/wiki/Q495032) | Organización; distinguir universidad, facultad y campus. |
| Museo Amparo | [Q3328379](https://www.wikidata.org/wiki/Q3328379) | Sede/museo de Puebla; no autoriza sus fotografías. |
| Hamlet | [Q41567](https://www.wikidata.org/wiki/Q41567) | Obra dramática de Shakespeare; no una función particular. |
| Palais Montcalm | [Q3360900](https://www.wikidata.org/wiki/Q3360900) | Recinto de Québec; distinto de su organización operadora. |

Palais Montcalm ya aparece como sede en el lote real de Artsdata, por ejemplo en
**Celebrating Celine - A New Day**. El nombre, dirección 995 Place d’Youville,
Québec/Canadá y coordenadas 46.812105, -71.213370 coinciden con el recinto.
La [dirección oficial](https://www.palaismontcalm.ca/joindre/) permite corroborarlo.

En Django Admin, una persona con permiso editorial busca el candidato, contrasta su
identidad y documenta la decisión antes de verificarla. Sólo las correspondencias
verificadas alimentan `sameAs`. El backend consulta `wbsearchentities`/`wbgetentities`;
no crea ni edita elementos en Wikidata y no ofrece un endpoint SPARQL propio.

## Qué significan estos datos

- **Schema.org:** vocabulario común para representar eventos, fechas, lugares y organizaciones.
- **JSON-LD:** JSON con contexto e identificadores que expresa relaciones entre entidades.
- **RDF:** modelo de relaciones sujeto–propiedad–objeto; Radar también lo entrega como RDF/XML.
- **QID:** identificador estable de una entidad de Wikidata.
- **sameAs:** afirma que dos identificadores representan la misma entidad, no sólo entidades relacionadas.
- **Linked Open Data:** datos con identificadores y relaciones reutilizables y derechos explícitos.
  Tener JSON o una URL pública no demuestra por sí solo que los datos sean abiertos.

## Recorrido verificable en test

1. Abre la [ficha de Temporada de Música de Cámara 2026](https://test.radarcultural.mx/backend/eventos/temporada-de-musica-de-camara-2026/).
   Revisa fuente, fechas originales, cuatro horarios internos y derechos de la descripción.
2. Compara su [JSON-LD](https://test.radarcultural.mx/backend/api/v1/events/temporada-de-musica-de-camara-2026/schema/)
   con su [RDF/XML](https://test.radarcultural.mx/backend/api/v1/events/temporada-de-musica-de-camara-2026/schema.rdf):
   deben conservar identidad, fechas, sede y cuatro `subEvent`.
3. Consulta la [exportación JSON-LD paginada](https://test.radarcultural.mx/backend/api/v1/exports/events.jsonld?page_size=10).
   Sigue el cursor emitido; no lo fabriques. Cada evento procede del catálogo público aprobado.
4. Inspecciona el código fuente HTML: JSON-LD y microdatos `itemscope`/`itemprop` describen
   la misma publicación. Pega la URL en el [validador de Schema.org](https://validator.schema.org/)
   para revisar su interpretación; la validación externa no se presume realizada.
5. Comprueba que `sameAs` sólo aparezca tras verificar una identidad. No inventes un QID para
   el concierto si lo identificado es su sede u obra. Revisa por separado licencias de hechos,
   descripciones e imágenes; CC BY del repositorio no relicencia los eventos importados.

Los seis recursos de la comprobación HTTPS respondieron 200 a través de Cloudflare.
El RDF se parseó como XML y el JSON-LD incluyó cuatro horarios. Esto comprueba las
representaciones publicadas; no equivale a certificar todos los datos o un grafo externo.

## Correspondencia real ya aplicada en TEST

La sede de `celebrating-celine-a-new-day-ebdd0fba` está verificada como Q3360900.
Una consulta real a Wikidata y una decisión editorial precedieron a su publicación.
El JSON-LD y RDF vivos incluyen ese sameAs; no se cambió fecha, sede o contenido del
evento. BUAP Q495032, Museo Amparo Q3328379 y Hamlet Q41567 siguen siendo ejemplos
de entidades candidatas, no correspondencias ya aplicadas a eventos arbitrarios.

Un difusor prepara un borrador con fuentes y puede comunicar una sugerencia de QID
y evidencia al equipo editorial. No recibe `catalog.verify_externalidentity` ni escribe
en Wikidata. El editor distingue sede, organización, obra y función antes de verificar.
Véase el [guion y consulta SPARQL](demostracion-reto.md), con resultados capturados.
