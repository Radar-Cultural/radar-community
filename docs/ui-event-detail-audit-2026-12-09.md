# Auditoría del flujo de ficha — 9 diciembre 2026

## Alcance y cobertura

Chromium local, Django/Vue 3 y CSS del proyecto. Se respetan `docs/design-system.md`,
tipografías y tokens existentes; no es un rediseño. Fichas Temporada de Música de Cámara
y Curso Cromatografía, datos públicos copiados a SQLite aislada, sin escrituras en vivo.
Scope: entender programa/lugar, navegar, datos/descargas, mapa y recuperación de guardados.
No incluye aún todos los eventos, cuentas ni todas las superficies de Radar.

| Dominio | Evidencia inspeccionada | Resultado |
| --- | --- | --- |
| Accesibilidad | Dos fichas, 98 pasos Tab, menú/diálogo/disclosure y 45 nodos AX con nombre; guardados error/reintento | Foco de error de mapa corregido localmente; lectores reales no verificados |
| Disposición | 320 px y texto ×2, anclas y header; guardados en 24 combinaciones | Sin pérdida global observada; zoom nativo y RTL no verificados |
| Escritura | Instrucciones, errores, estado de sesión, idioma de controles | Recuperación de guardados corregida; traducciones pendientes #92 |
| Tipografía | Fuentes cargadas, reflujo de dos fichas y texto ampliado | Sin corte observado; espaciado personalizado no verificado |
| Colores | 21 pares seleccionados de texto/control por tema sobre fondo sólido | 7,99–18,79:1; header translúcido, imágenes, bordes y foco sin medir |
| UI/movimiento | Menú/tema, estados de mapa, permiso denegado y fallback2D | Pin sin acción #104; movimiento de toda la ficha no verificado |

## Hallazgos consolidados

| Severidad | Dominio | Ubicación | Antes | Después / estado | Motivo |
| --- | --- | --- | --- | --- | --- |
| HIGH | Escritura | `frontend/src/api/notifications.ts:42`, `EventSaveControl.vue:10` | Caída de sesión parece logout; error de lectura sin reintento | #102: distinguir rechazo real, estado completo y reintento con foco | Evitar una instrucción engañosa y permitir recuperar el flujo |
| HIGH | Disposición | `backend/apps/events/templates/events/detail.html:182,186,188` | Comas decimales causan mapa vacío y URL no interpretable | #103: `unlocalize` en atributos y enlaces; montaje real comprobado | Pérdida de función según idioma |
| MEDIUM | Accesibilidad | `backend/apps/events/templates/events/detail.html:256` | Error del módulo deja foco en BODY | #103: rehabilitar y enfocar botón | Volver a intentar sin rehacer navegación; no se atribuye por sí solo un fallo WCAG AA |
| MEDIUM | UI | `EventLocationMap.vue:108`, `MapFallback.vue:309` | Pin-button sin manejador de selección en detalle | #104 pendiente: marcador informativo o acción útil | Control aparente sin resultado; probar también mapa general/widgets al cambiarlo |
| MEDIUM | Escritura | `detail.html:44,198,244`, `EventLocationMap.vue:30` | Controles/mensajes en español con documento inglés | Añadido al pendiente #92 | La interfaz mezcla idiomas; no alterar el idioma original del evento |

## Verificación y límites

Los JSON-LD/RDF/ICS de las dos fichas responden 200 con tipos correctos. Anclas y datos
se recorrieron por teclado. Con WebGL o teselas bloqueados se ofrece 2D/aviso; geolocalización
denegada conserva dirección y geolocalización ficticia produjo distancia local. Abrir/salir
fullscreen con botones pasó; Escape sintético headless no es evidencia del navegador real.
Pares medidos no se extrapolan a imágenes o superficies acrílicas. Targets menores de24px
no se calificaron sin terminar análisis de excepciones y separación.

El texto ×2 duplica el tamaño computado de cada elemento por CSS, sin escalar contenedores:
es prueba de estrés, no zoom nativo, y excluye pseudo-elementos. Árbol AX no equivale a lector
de pantalla real. No hubo pruebas con usuarios, medición de satisfacción ni certificación WCAG.

Fuentes: [reflujo](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html),
[foco visible sin ocultación](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html)
y [objetivos de24px con excepciones](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
Guía de trabajo: `better-interface` y sus seis dominios; recomendaciones de gusto no se
clasificaron como defectos. La muestra anterior de50fichas sigue siendo sólo un barrido.

## Veredicto acotado

Approve para las dos correcciones locales comprobadas (#102/#103), sujeto a CI y revisión.
Quedan los MEDIUM documentados. No se aprueban por este informe lectores, zoom nativo,
contraste no medido, todas las animaciones ni el resto de la plataforma. Sin despliegue.
