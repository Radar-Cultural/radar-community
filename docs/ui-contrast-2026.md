# Contraste de la renovación visual

Medición WCAG mediante luminancia sRGB: (L mayor + 0.05)/(L menor + 0.05).
Chromium, temas reales, muestreo por scroll de catorce vistas, más el control de DRF corregido.
Se componen capas alfa y se convierten colores CSS modernos a sRGB; valores mostrados redondeados.
No incluye etiquetas raster OSM, texto decorativo aria-hidden, contenido sin renderizar ni todos los estados posibles.
No es una certificación AA integral. La falta de pausa visible del carrusel se documenta por separado.

| Tema | Texto | Fondo compuesto | Ratio | Áreas |
| --- | --- | --- | ---: | --- |
| dark | `#0b0a0f` | `#f7f5f0` | 18.11:1 | agenda, home |
| dark | `#0b0a0f` | `#ffb5ae` | 11.72:1 | collaborate, editor, private, widgets |
| dark | `#121116` | `#f7f5f0` | 17.25:1 | home |
| dark | `#121116` | `#ff5a4f` | 6.11:1 | agenda, home, portal, schema, studio |
| dark | `#121116` | `#ffffff` | 18.79:1 | map |
| dark | `#404040` | `#ffffff` | 10.37:1 | map |
| dark | `#cbc5ce` | `#0b0a0f` | 11.66:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, server-widget, studio, widgets |
| dark | `#cbc5ce` | `#15131c` | 10.84:1 | agenda, collaborate, detail, editor, home, map, portal, private, schema, studio, widgets |
| dark | `#cbc5ce` | `#16141d` | 10.78:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, studio, widgets |
| dark | `#eeeeee` | `#121116` | 16.20:1 | browse |
| dark | `#f7f5f0` | `#0b0a0f` | 18.11:1 | agenda, collaborate, detail, editor, embed, home, map, portal, private, schema, studio, widgets |
| dark | `#f7f5f0` | `#121116` | 17.25:1 | browse |
| dark | `#f7f5f0` | `#15131c` | 16.82:1 | agenda, collaborate, detail, editor, home, map, portal, private, schema, studio, widgets |
| dark | `#f7f5f0` | `#16141d` | 16.73:1 | agenda, collaborate, detail, editor, embed, home, map, portal, private, schema, studio, widgets |
| dark | `#f7f5f0` | `#6b1536` | 10.79:1 | home |
| dark | `#faf8f5` | `#0b0a0f` | 18.61:1 | browse, server-widget |
| dark | `#faf8f5` | `#16141d` | 17.20:1 | browse |
| dark | `#ffb5ae` | `#0b0a0f` | 11.72:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, server-widget, studio, widgets |
| dark | `#ffb5ae` | `#121116` | 11.16:1 | browse |
| dark | `#ffb5ae` | `#16141d` | 10.83:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, widgets |
| dark | `#ffffff` | `#6b1536` | 11.76:1 | detail |
| light | `#121116` | `#f5ece8` | 16.15:1 | home |
| light | `#121116` | `#f7f5f0` | 17.25:1 | home |
| light | `#121116` | `#faf8f5` | 17.73:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, server-widget, studio, widgets |
| light | `#121116` | `#ff5a4f` | 6.11:1 | agenda, home, portal, schema, studio |
| light | `#121116` | `#fffffe` | 18.73:1 | agenda, collaborate, detail, editor, home, map, portal, private, schema, studio, widgets |
| light | `#121116` | `#ffffff` | 18.79:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, studio, widgets |
| light | `#333333` | `#ffffff` | 12.63:1 | browse |
| light | `#404040` | `#ffffff` | 10.37:1 | map |
| light | `#504b55` | `#ebece5` | 7.13:1 | browse |
| light | `#504b55` | `#faf8f5` | 7.99:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, server-widget, studio, widgets |
| light | `#504b55` | `#fffffe` | 8.44:1 | agenda, collaborate, detail, editor, home, map, portal, private, schema, studio, widgets |
| light | `#504b55` | `#ffffff` | 8.47:1 | agenda, collaborate, detail, editor, embed, home, map, portal, private, schema, studio, widgets |
| light | `#6b1536` | `#f5ece8` | 10.11:1 | home |
| light | `#6b1536` | `#faf8f5` | 11.09:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, server-widget, studio, widgets |
| light | `#6b1536` | `#ffffff` | 11.76:1 | agenda, browse, collaborate, detail, editor, embed, home, map, portal, private, schema, widgets |
| light | `#cbc5ce` | `#0b0a0f` | 11.66:1 | agenda, collaborate, editor, home, map, private, widgets |
| light | `#eeeeee` | `#121116` | 16.20:1 | browse |
| light | `#f7f5f0` | `#0b0a0f` | 18.11:1 | agenda, collaborate, editor, home, map, private, widgets |
| light | `#f7f5f0` | `#121116` | 17.25:1 | browse |
| light | `#f7f5f0` | `#6b1536` | 10.79:1 | home |
| light | `#faf8f5` | `#121116` | 17.73:1 | agenda, home |
| light | `#faf8f5` | `#6b1536` | 11.09:1 | collaborate, editor, private, widgets |
| light | `#ffb5ae` | `#0b0a0f` | 11.72:1 | agenda, collaborate, editor, home, map, private, widgets |
| light | `#ffffff` | `#121116` | 18.79:1 | browse |
| light | `#ffffff` | `#6b1536` | 11.76:1 | detail |

Todos los pares de texto HTML medidos después de las correcciones superan 4.5:1, incluido el texto grande.
Las marcas de subrayado se verifican también por cálculo de su capa más intensa:

| Uso | Texto / fondo | Ratio |
| --- | --- | ---: |
| Subrayado, claro | `#121116` / `#f09260` | 8.04:1 |
| Subrayado, oscuro | `#f7f5f0` / `#9a3c0d` | 6.37:1 |
| Subrayado sobre tarjeta oscura | `#f7f5f0` / `#9e4012` | 6.03:1 |
| Header claro 94 %, debajo negro | `#504b55` / `#f0f0f0` | 7.43:1 |
| Header oscuro 94 %, debajo blanco | `#cbc5ce` / `#24222b` | 9.28:1 |
| Foco claro | `#6b1536` / `#faf8f5` | 11.09:1 |
| Foco oscuro | `#ffb5ae` / `#0b0a0f` | 11.72:1 |
| Foco del bloque vino | `#f7f5f0` / `#6b1536` | 10.79:1 |

Bordes de campos (umbral no textual 3:1):

| Borde / fondo | Ratio |
| --- | ---: |
| `#868486` / `#faf8f5` | 3.50:1 |
| `#88888a` / `#ffffff` | 3.54:1 |
| `#89888b` / `#faf8f5` | 3.32:1 |
| `#77727c` / `#16141d` | 3.89:1 |

## Paneles de propuestas y conexiones

Muestreo adicional por scroll de las dos vistas privadas/públicas y el portal ampliado:
33 combinaciones de texto/fondo/tamaño, sin fallos del umbral aplicable. Las combinaciones
de color ya están incluidas en la tabla anterior; no se introdujo una paleta nueva.
