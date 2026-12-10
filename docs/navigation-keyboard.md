# Menú móvil: recorrido de teclado y nombres traducidos

Al abrir el menú con Enter, el siguiente Tab saltaba al contenido y cerraba el desplegable.
Sus enlaces están antes del botón en el DOM. Ahora la apertura coloca el foco en el primer
enlace después de renderizarlo; Tab recorre las opciones y Escape vuelve al botón. Se conserva
el orden de escritorio, el cierre al salir del encabezado y el clic fuera. No se introduce un
menú modal, una trampa de foco o roles ARIA de aplicación.

La apertura comprueba que el menú siga abierto después de `nextTick`: un cierre anterior al
render no enfoca enlaces ocultos. Los nombres Abrir/Cerrar menú usan las traducciones ya
existentes, sin cambiar catálogos ni el contenido cultural. Issue #137; auditoría general #92.

## Hallazgos y alcance

| Severidad | Lugar | Antes | Después | Motivo |
| --- | --- | --- | --- | --- |
| Media | `frontend/src/components/SiteHeader.vue`, apertura | Tab no recorría el contenido desplegado hacia delante. Era necesario conocer el recorrido inverso. | Foco inicial en Agenda, recorrido nativo y Escape al control. | Orden de foco comprensible, principio de WCAG 2.4.3. No se afirma que antes no existiera ninguna alternativa de teclado. |
| Media | Mismo componente, nombre accesible | `html lang=en/fr/pt`, botón anunciado en español. | Nombres localizados de abrir y cerrar, también como nombre computado de botón. | Idioma coherente de la interfaz; relacionado con WCAG 3.1.2. |

Referencias primarias: [orden de foco](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html)
y [reflujo](https://www.w3.org/WAI/WCAG22/Understanding/reflow).

## Pruebas realizadas

El runner usa el App/Vue compilado real, un servidor estático local y respuestas anónimas
vacías de prueba para lecturas API; rechaza escrituras. No modifica cuentas o eventos ni
accede a un backend real. El build anterior falla el caso de foco después de Enter;
la [evidencia sanitizada](evidence/2026-12-09-navigation-keyboard/results.json) conserva
también el nombre español observado con idioma inglés.

Pasaron 38 recorridos en Chromium y los mismos 38 en Brave, con perfiles temporales:

- 32 combinaciones: ES/EN/FR/PT × 1440/768/390/320 px × claro/oscuro.
- Seis con zoom nativo: ventana de 1280 px, 100/200/400 % × claro/oscuro.
- Primer Tab al enlace para saltar; apertura del menú con teclado, Agenda y siguiente opción,
  foco con indicador visible y no completamente cubierto, Escape, cierre con clic fuera y
  recorrido de salida del encabezado. Se comprueban nombres accesibles con `getByRole`.
- Acceso a preferencias desde el menú, foco en el selector de idioma y Escape al botón Aa,
  visible aunque la entrada del menú ya esté cerrada. Movimiento reducido del sistema activo.
- Sin errores JS ni desborde horizontal de página en estos recorridos.

Además, una prueba focal por navegador con movimiento normal comprobó doble clic rápido,
cierre sin foco en enlaces ocultos y Escape al botón. La animación conservó sus 320 ms.
Los motores observados fueron Chromium 159.0.8154.6 y Brave/Chromium 158.0.8127.92
(Brave Browser 158.1.100.59).

El zoom **no** se simuló con CSS o pinch. Se configuró la preferencia nativa del perfil
aislado y se comprobó, respectivamente, viewport 1280/640/320 CSS px y DPR 1/2/4, con
`visualViewport.scale=1` y CSS zoom=1. La estructura de preferencias se contrastó con el
[código de Chromium](https://chromium.googlesource.com/chromium/src/+/lkgr/chrome/browser/ui/zoom/chrome_zoom_level_prefs.cc).
Un intento inicial con una preferencia mal estructurada no aplicaba zoom y se descartó.
Las capturas finales usan CDP sin clip CSS: el clip de Playwright recortaba la captura con
zoom nativo y viewport automático. Ese recorte era del capturador, no evidencia de UI rota.

Se inspeccionaron capturas de móvil oscuro, tableta oscura y Brave al 400 % en claro.
El desplegable conserva scroll propio para recorrer sus opciones con poca altura. El botón
de preferencias mide 16,34:1 en claro y 4,89:1 en oscuro para texto normal; no se modificaron
colores a partir de una impresión visual. Esta medición no cubre todos los colores del sitio.

![Foco en la primera opción, móvil oscuro](evidence/2026-12-09-navigation-keyboard/navigation-390-dark.png)

![Brave con zoom nativo al 400 %](evidence/2026-12-09-navigation-keyboard/navigation-native-400-light.png)

## Reproducir

La prueba de navegador es opcional y está separada del glob de pruebas Node; **CI no ejecuta
esta matriz de navegador**. Requiere Playwright disponible en el entorno de QA, no añade una
dependencia al producto o al lockfile. Desde `frontend/`, después del build y con el servidor
local ya iniciado:

```bash
RADAR_BASE_URL=http://127.0.0.1:5198 \
RADAR_EVIDENCE_DIR=/tmp/radar-navigation-evidence \
node tests/browser/navigation-keyboard.mjs
```

Opcionalmente, `RADAR_PLAYWRIGHT_MODULE` apunta a la instalación de Playwright y
`RADAR_BROWSER_EXECUTABLE` al ejecutable Chromium/Brave que se vaya a probar. El runner rechaza
orígenes remotos, usa perfiles nuevos y no copia el perfil personal. Sin esas variables usa
la instalación/resolución normal de Playwright. Formato, lint, tipos, tres archivos Node y
build del frontend pasan; el aviso de tamaño del bundle MapLibre es anterior a este cambio.

## Límites y pendientes

La página de código de conducta sirvió de soporte al componente. Su cuerpo continúa en
español al elegir otros idiomas: permanece en #92. No se probó lector de pantalla real,
dictado, alto contraste del sistema, todas las fichas o todos los estados autenticados con
esta matriz. La prueba verifica el primer foco en Saltar al contenido, no su activación.
No es una certificación WCAG o aprobación universal de UX. Los 76 recorridos no son 76
usuarios y las respuestas de prueba no demuestran disponibilidad de una API real.

No hay cambios de backend, modelos, datos, imágenes de eventos, créditos o dependencias.
No se modificó el candidato congelado ni se desplegó. Las capturas son evidencia de QA.

**Approve sólo para el cambio de cabecera inspeccionado.** La auditoría completa sigue abierta.
