# Posición y encuadre de marcadores

Corrige #71, detectado al revisar las capturas públicas posteriores a #70.
El render de botones reemplazaba `className` y eliminaba `maplibregl-marker`, necesaria
para posición absoluta y origen0/0. Los marcadores siguientes heredaban desplazamientos
del flujo HTML: no era un error de coordenadas de la fuente. Ahora se conserva la clase
del motor y sólo se alternan las clases de Radar.

El encuadre sin centro explícito usa el menor intervalo longitudinal, independiente del
primer evento. Se conserva la referencia explícita de círculos/conexiones. El catálogo
real entre América, Europa y Asia pasa de un intervalo de 263° a 219°. Mapa y lista se apilan
en tablet; un cambio real de tamaño vuelve a encuadrar los puntos o el radio elegido.

Pruebas geométricas con Node: intervalo entre continentes, orden de entrada, antimeridiano,
referencia explícita0/179, único/vacío y encuadre2D. No hay dependencia nueva. Además,
instalación congelada, formato, lint, tipos y build correctos. El catálogo público real se
consultó por GET y sirvió como respuesta local de prueba:21 eventos, 19 con coordenadas;
no se inventaron ni importaron eventos ni se modificaron datos de producción.

[12 recorridos](evidence/2026-12-08-map-fit/review.json): 1440×900,768×1024,390×844,
claro/oscuro y modos WebGL/2D. En todos, la suma de puntos y tamaños de grupos representa
los 19 eventos con coordenadas y ningún botón queda cortado por el contenedor. Los dos
sin punto siguen accesibles desde la lista. No hubo errores JS ni desborde de página.
La lectura del catálogo se hizo contra producción; el recorrido UI fue local y no
sustituye CI o verificación pública tras activar la corrección.


## Publicación verificada

PR [#72](https://github.com/Radar-Cultural/radar-community/pull/72) integrado con CI
verde como `63250aa0f819bf0f6d9fa0dcc24feb56b8bfbafd`. CI de main también verde.
La release `20261208-map-fit-95c5a2a` está activa en TEST y producción; primero se validó
TEST y después se activó producción. Respaldo correcto, sin migraciones ni importaciones,
y con 258/50 registros y flags conservados. Sólo cambió la ruta de estáticos; no se
modificaron Nginx, Cloudflare, unidades systemd ni otras aplicaciones.

Ambos dominios pasaron seis combinaciones de tamaño/tema, modos avanzado y compatible,
filtros, paginación, círculo de 500 km y widget oscuro. El conteo de puntos y grupos
representa todos los eventos con coordenadas de la página inicial: 21 en TEST y 19 en
producción, sin recortes de marcadores. Son 36/21 eventos cargados, respectivamente;
los restantes sin coordenadas permanecen en la lista. Brave de escritorio con perfil
temporal también comprobó ambos dominios con WebGL y 2D. La configuración personal del
navegador de Sergio queda fuera de esa prueba.

API 200, no-store/Cloudflare DYNAMIC, assets 200, OG PNG 200 de portada y mapa con agente
Facebook, TEST noindex y producción indexable. No hubo errores JS ni HTTP inesperados.
El build compilado también pasó los 12 casos con el payload público servido localmente.

Evidencia: [TEST](evidence/2026-12-08-map-fit/public/test.json),
[producción](evidence/2026-12-08-map-fit/public/production.json),
[Brave](evidence/2026-12-08-map-fit/public/brave.json),
[HTTPS](evidence/2026-12-08-map-fit/public/https.json) y
[compilado](evidence/2026-12-08-map-fit/compiled.json).

Artefacto SHA256: `c12a9685341de317b70aac74b4b8cf2ec66809dcdf695dcc88b2591089ddfb51`.
Manifiesto SHA256: `9d5c94f89a9c6685d42eedb4448ca9a7a1cbb6a4ce8505bfbc8a7aebfddd92fe`.
