# Investigación visual y contrato de movimiento para v0.2.0

Esta nota registra decisiones del rediseño de noviembre de 2026. Las referencias son inspiración;
no se copiaron archivos, logos, fotografías ni código de otros sitios. El proyecto usa Vue 3 y
CSS propio, por lo que los registros de componentes React se evaluaron como patrones y no se
instalaron.

| Fuente o concepto | Evidencia | Hallazgo y decisión | Adaptación y prueba |
|---|---|---|---|
| Manual de identidad de Radar Cultural | Imagen adjunta al encargo; Poppins Semibold y geometría de marca | Aplicar arco abierto, punto y ondas; adaptar la paleta a la petición de retirar el azul/violeta de la interfaz | Marca SVG original en encabezado y favicon; coral en acciones y señales |
| Craftwork Interface | [The Power Plant](https://craftwork.design/curated/website/the-power-plant), [Berlin Biennale](https://craftwork.design/curated/website/berlin-biennale), [Siena Film Foundation](https://craftwork.design/curated/website/siena-film-foundation) | Adaptar jerarquía editorial y numeración de líneas de trabajo; descartar fondos y composiciones ajenos | Portada asimétrica, agenda en filas y sección CoAfina con tres líneas y equipo documentado |
| Awwwards | FŪDO, Japanese American National Museum, Cornwall Museum & Art Gallery, Readymag NYC Community Event, inspeccionados con el conector | Usar ritmo editorial, fotografía a escala y contraste entre secciones; evitar copiar su marca o composición | Portada blanca con fotografía amplia, sección cartográfica oscura y navegación compacta |
| Mobbin | [SeatGeek Events](https://mobbin.com/explore/screens/ae1c5881-95fb-4fd4-b8a2-53e78993722e), [Luma Empty Events](https://mobbin.com/explore/screens/644e148a-8ebf-409f-b9ba-5f46fe0894c0) | Adaptar búsqueda visible y estado vacío con recuperación | Agenda con búsqueda, filtros, paginación, vacío y error, probados con API local |
| Httpster y Land-book | [Httpster Culture](https://httpster.net/type/culture/), [Land-book](https://land-book.com/) | Httpster sirve como referencia de composición editorial. Land-book no produjo un caso pertinente comprobable en esta sesión; descartar incorporación directa | Se mantiene fotografía editorial propia; ninguna plantilla externa |
| The Component Gallery | [Combobox](https://component.gallery/components/combobox/) | Un combobox añade complejidad de teclado y búsqueda que no requiere el catálogo piloto; adaptar con `select` nativo | Etiqueta visible, carga de categorías y selección por teclado |
| HeroUI, Space UI | [Select HeroUI](https://heroui.com/en/docs/react/components/select), [Space UI](https://www.spaceui.one/docs) | Descartar código React; conservar anatomía accesible de etiqueta y control | Controles nativos Vue con foco y estados deshabilitados |
| ForgeUI, Animate UI, Vengeance UI, UIlora | [ForgeUI](https://forgeui.in/docs/introduction), [Animate UI](https://animate-ui.com/docs/react), [Vengeance UI](https://www.vengenceui.com/), [UIlora](https://www.uilora.com/) | Descartar dependencias React, efectos de alto costo o piezas premium; no aportan al recorrido de la agenda | GSAP existente para narrativa, CSS y controles nativos para la tarea |
| shadcn/ui, Spectrum UI y otros registros | [shadcn/ui](https://ui.shadcn.com/), [Spectrum](https://spectrum.adobe.com/) | Adaptar principios de composición, variantes y estados; no ejecutar CLI React sobre Vue | Componentes Vue existentes y semántica nativa; no se añadieron bibliotecas incompatibles |
| Poppins | [Fontsource](https://fontsource.org/fonts/poppins/about) | Aplicar tipografía del manual, licencia OFL-1.1; autohospedada | Dos familias como máximo y artefacto de licencia junto al build |

El MCP de Craftwork devolvió vistas y metadatos de las referencias; su herramienta disponible
no expone el control «Copy prompt». Por ello no se usó ni se atribuyó ningún prompt de terceros.

## Contrato visual

| Efecto | Lugar y propósito | Implementación | Fallback y verificación |
|---|---|---|---|
| Entrada cinematográfica | Primer viewport: enfocar titular e imagen editorial | Secuencia GSAP corta de copia e imagen, sin pantalla de espera | Contenido visible en `prefers-reduced-motion`; comprobar 1440×900 |
| Parallax de scroll | Portada y relato: añadir profundidad sin impedir la lectura | ScrollTrigger sólo sobre imágenes y transformaciones | Sin secciones fijadas; movimiento omitido cuando se solicita reducirlo |
| Acento de cartografía | Señalar la transición hacia el mapa | Arco abierto con transformación leve de scroll | Sin animación con movimiento reducido |
| Carga de datos | Agenda: espera real de la API | Estado de carga, error, reintento, vacío y resultado | Mensajes `role=status` o `role=alert`; prueba con respuesta 503 |

El rediseño sustituyó por completo la composición anterior de título centrado y fotografías
flotantes. Se retiró una pantalla de introducción que cubría el contenido durante un tiempo fijo,
porque no correspondía a una espera real. Se revisaron capturas iniciales de la portada en Firefox
headless a 390×844, 768×1024 y 1440×900, y capturas de agenda, mapa, cuenta, publicación y widgets
en escritorio. La revisión de interacción con teclado y el mapa con teselas cargadas sigue pendiente.
