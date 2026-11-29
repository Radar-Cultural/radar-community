# Descubrimiento por buscadores y agentes

La landing se entrega con título, descripción, canonical, OG/Twitter y WebSite JSON-LD
sin ejecutar JavaScript. El portal Django añade DataCatalog, enlaza OpenAPI y ofrece
`platform.jsonld` sin datos personales. La API pública añade Link service-desc/describedby;
las respuestas JSON no se indexan como páginas duplicadas. Las fichas canónicas HTML
incluyen metadatos de eventos, microdatos y JSON-LD y sólo figuran en sitemap si son públicas.

`robots.txt` permite páginas públicas y excluye cuenta, sesión, paneles e inserciones.
TEST conserva Disallow / y noindex: un entorno de pruebas no debe competir con el dominio
principal. `llms.txt` enlaza contratos y formatos, describe paginación, moderación, derechos
y límites. Es una orientación voluntaria: no concede acceso ni garantiza indexación.
La futura integración MCP está en #42; no se anuncia una herramienta activa.

Los OG de inicio y mapa son PNG 1200×630 originales: marca y cartografía esquemática,
sin puntos de eventos inventados ni solicitudes de teselas. Cuando una ficha tiene imagen
autorizada, OG y Twitter usan directamente su URL; no se declaran dimensiones falsas.
Sin imagen se genera la tarjeta con fecha y recinto desde el evento público. Las retiradas
revalidan tanto la ficha como la imagen WebP local; las redes externas pueden conservar
copias que Radar no controla. No se descarga ninguna imagen al solicitar un OG.

Operación: la ruta raíz llms.txt puede servirse como archivo del build o redirigirse al
endpoint Django de la misma instancia. Ningún metadato incluye domicilios particulares;
los datos del aviso sólo se entregan desde configuración privada de la instancia.
