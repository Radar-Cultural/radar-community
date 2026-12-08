# Posición y encuadre de marcadores

Corrige #71, detectado al revisar las capturas públicas posteriores a #70.
El render de botones reemplazaba `className` y eliminaba `maplibregl-marker`, necesaria
para posición absoluta y origen0/0. Los marcadores siguientes heredaban desplazamientos
del flujo HTML: no era un error de coordenadas de la fuente. Ahora se conserva la clase
del motor y sólo se alternan las clases de Radar.

El encuadre sin centro explícito usa el menor intervalo longitudinal, independiente del
primer evento. Se conserva la referencia explícita de círculos/conexiones. El catálogo
real entre América, Europa y Asia pasa de un intervalo263° a219°. Mapa y lista se apilan
en tablet; un cambio real de tamaño vuelve a encuadrar los puntos o el radio elegido.

Pruebas geométricas con Node: intervalo entre continentes, orden de entrada, antimeridiano,
referencia explícita0/179, único/vacío y encuadre2D. No hay dependencia nueva. Además,
instalación congelada, formato, lint, tipos y build correctos. El catálogo público real se
consultó por GET y sirvió como respuesta local de prueba:21 eventos,19 con coordenadas;
no se inventaron ni importaron eventos ni se modificaron datos de producción.

[12 recorridos](evidence/2026-12-08-map-fit/review.json): 1440×900,768×1024,390×844,
claro/oscuro y modos WebGL/2D. En todos, la suma de puntos y tamaños de grupos representa
los19eventos con coordenadas y ningún botón queda cortado por el contenedor. Los dos
sin punto siguen accesibles desde la lista. No hubo errores JS ni desborde de página.
La lectura del catálogo se hizo contra producción; el recorrido UI fue local y no
sustituye CI o verificación pública tras activar la corrección.
