# Mapa de ficha y coordenadas por idioma — #103

El formato localizado de Django convertía 19.019740 en `19,019740` para es/fr/pt.
El inicializador usa `Number()`: no montaba el mapa y el botón desaparecía al cargar el
módulo. En inglés funcionaba. Los enlaces a /mapa recibían las mismas cadenas incorrectas.

`detail.html` usa `unlocalize` en data-lat/data-lon y en ambos enlaces que llevan coordenadas.
No altera el idioma del texto ni el formato visible de fechas. Además devuelve el foco
al botón de mapa tras un error de carga; conserva anuncio y enlace de recuperación.
No cambian modelos, API, coordenadas guardadas, URLs canónicas, imágenes o créditos.

## Verificación local

- Prueba roja: seis fallos de coma decimal en es/fr/pt.
- Dos pruebas nuevas comprueban atributos y query con es-MX/en/fr/pt, con/sin assets;
  16 pruebas relacionadas y suite de418 correctas,16 omitidas en SQLite.
- Ruff format/check de todo backend, Django check, migraciones sin deriva y diff-check pasan.
- Doce combinaciones de idioma/tamaño: coordenadas y enlaces con punto, sin desborde;
  bloquear el módulo y activar por Enter muestra aviso y devuelve foco al botón.
- Montaje positivo real es-MX, Django8026 + módulo Vite5178: EventLocationMap visible,
  exactamente1pin 2D, sin pageerror ni desborde a390px. Se bloquearon hosts externos:
  el fallback no valida disponibilidad de teselas ni el renderer WebGL completo.

Evidencia en `evidence/2026-12-09-detail-map-coordinates/`. CI se registra en el PR tras
observarlo. Rama independiente de #98/PR99; no incluye la sede de programa. El pin sin
acción está en #104 y traducciones pendientes en #92. No se fusionó ni se desplegó.
