# Sistema visual de Radar Cultural

## Dirección

La interfaz presenta una **cartografía cultural viva** editorial, alegre, familiar y profesional.
La portada invita a descubrir el catálogo con un titular centrado y un carrusel de eventos públicos
reales. Las audiencias se presentan en tarjetas escalonadas con geometría propia, sin representar
alianzas ni personas reales por inferencia. Un relato isométrico explica compartir, revisar,
encontrar y conectar; se identifica como ilustración, sin prometer navegación en tiempo real.
La agenda muestra tarjetas legibles, filtros explícitos y procedencia. Las fichas provienen de
Django para conservar HTML indexable, fuentes y respuestas 404 auténticas.

El símbolo, los arcos abiertos, las rutas y los cinco motivos SVG originales (libro, música,
escena, cine y artes visuales) conectan la marca con el contenido. Son geometría decorativa;
no sustituyen información del catálogo. Las marcas tipográficas conservan texto real en HTML.
La portada usa geometría original e imágenes de eventos procedentes de la API, con su crédito
y licencia cuando existen. Los activos editoriales heredados no se presentan como eventos reales.

## Paleta y tipografía

| Uso              | Valor     |
| ---------------- | --------- |
| Fondo claro      | `#faf8f5` |
| Tarjeta clara    | `#ffffff` |
| Tinta            | `#121116` |
| Fondo oscuro     | `#0b0a0f` |
| Tarjeta oscura   | `#16141d` |
| Texto claro      | `#f7f5f0` |
| Coral principal  | `#ff5a4f` |
| Ámbar secundario | `#ea580c` |
| Vino secundario  | `#6b1536` |

- Marca y títulos: Poppins Semibold/Bold, autohospedada bajo OFL-1.1.
- Lectura, controles y metadatos: Instrument Sans Variable, autohospedada.
- Tema claro por defecto: superficie cálida y tinta. Coral y ámbar se reservan para rellenos y
  decoración; el titular acentuado y el texto pequeño de acento usan vino.
- Tema oscuro: superficie tinta y texto claro. El acento de texto pequeño usa coral pálido
  `#ffb5ae`. Las acciones con relleno coral usan tinta oscura encima.
- Foco: contorno visible de 3 px en vino o coral pálido, sin desaparición animada.

Las licencias de las fuentes acompañan los archivos en el repositorio. El tema se guarda con la
clave `radar-theme`; la ficha HTML de Django usa la misma clave.

## Páginas

- **Portada:** carrusel de hasta ocho eventos aleatorios públicos, audiencias con seis símbolos
  propios y relato de cuatro pasos. El carrusel se desplaza continuamente a 27 px/s, sin controles
  de reproducción por petición de producto. El foco de teclado detiene el carrusel y muestra el
  enlace original; se detiene fuera de vista y con la pestaña oculta. Con movimiento reducido
  usa una lista horizontal nativa, sin duplicados ni autoplay. Conserva carga, error, reintento y
  vacío. La ficha consultable y el diagrama agenda/mapa/widget demuestran el valor con datos reales.
  La ausencia deliberada de un control visible de pausa impide afirmar cumplimiento de WCAG 2.2.2.
- **Agenda:** encabezado editorial con geometría CSS, búsqueda y filtros, tarjetas con fecha,
  categoría y lugar, con bordes redondos e imágenes completas o geometría de reemplazo. La agenda
  no usa pila: ofrece descubrimiento aleatorio o por gustos declarados, orden cronológico y orden
  por distancia. La selección automática usa gustos cuando el servidor los aplica; «Explorar al azar»
  es temporal y no modifica preferencias. Los filtros de fecha y radio son independientes. En móvil los filtros se abren
  bajo un control nativo para que los eventos sigan siendo fáciles de encontrar. El catálogo,
  los resultados y los mensajes provienen del API; conserva carga, vacío, error y paginación.
- **Mapa:** MapLibre carga bajo demanda en un componente Vue propio que adapta los patrones
  de mapcn. Paleta y controles del tema activo, teselas OSM desaturadas (invertidas en oscuro),
  pines de la página pública actual, lista accesible y modal nativo. Geolocalización explícita,
  modo de colocar/arrastrar punto, alternativa por coordenadas y por centro visible. Fecha y radio
  son filtros independientes. El sondeo sólo acompaña consultas en curso; no retrasa la red.
  Las distancias se identifican como línea recta. No se consulta un proveedor de direcciones.
- **Colaborar:** cuatro secciones con tareas, etiquetas, releases y verificaciones reales de GitHub. Consulta periódica con pausa y fecha de actualización; los formularios preparan una propuesta que la persona confirma en GitHub. La recepción nativa usa borradores de la cuenta, confirmación de publicación/código de conducta y moderación; GitHub conserva su conversación independiente. El flag proposals_enabled controla la recepción y la lectura pública. Con la recepción cerrada se conserva consulta y retirada propias.
- **Cuenta y publicar:** registro/acceso por sesión, perfil difusor, preferencias y equipos mediante
  las API privadas existentes. Invitaciones de un solo uso, permisos y abandono con confirmación;
  su código se mantiene en memoria. Borradores propios o de equipo, zona horaria de origen y
  previsualización en la del visitante, guardado, descarte con confirmación y envío a revisión.
  El registro público y las contribuciones están desactivados por defecto en producción.
- **Navegación y cierre:** barra flotante acrílica con alternativa opaca, menú móvil nativo,
  cuenta y tema. El pie conecta con agenda, mapa, colaboración, datos y textos provisionales;
  cuatro piezas SVG se recomponen sólo mientras están visibles, estáticas con movimiento reducido.
- **Portal de datos:** Django Templates mantiene portal, esquema, widget y API navegable.
  Documentación con siete temas, enlaces al contrato, comandos copiables y lectura JSON explícita.
  Esquema seleccionable con lista alternativa; no expone campos privados.
- **Marca y metadatos:** símbolo SVG propio e iconos raster dentro de la zona segura. Metadatos
  OG/Twitter y canonical en el HTML inicial de once páginas; imágenes PNG originales de 1200×630
  renderizadas en Django. La imagen de evento exige visibilidad pública en cada petición.
  PWA con manifiesto y aviso sin conexión; no almacena catálogo, API, sesiones ni teselas.
- **Widgets:** generador de agenda en lista, tarjetas o mapa. Filtros de texto, disciplina,
  modalidad, organización, recinto, ventana de fechas y selección de hasta doce eventos públicos.
  Personalización por tema, acento decorativo, espaciado, bordes, imágenes y resumen; sin CSS ni
  scripts arbitrarios. La configuración sólo actualiza la vista previa al aplicar. La selección
  personal requiere sesión y excluye borradores; la selección de IDs es fija y se revalida contra
  el catálogo público. El intercambio inverso se gestiona por administradores de organizaciones verificadas: dominio pendiente, prueba DNS, credenciales de servidor acotadas, rotación/revocación y actividad paginada. El flag site_integrations_enabled cierra creación/intercambio; conserva consulta y revocación. Las credenciales sólo se muestran una vez en la respuesta privada y se mantienen en memoria de esa pantalla, nunca en localStorage, VITE ni iframe.
  El iframe es de ancho adaptable, altura elegible y desplazamiento interno; no solicita ubicación.
  El motivo SVG de artes visuales tiene fondo transparente en ambos temas. El tema del widget
  es una opción independiente: «Del dispositivo» sigue el sistema, mientras «Claro» y «Oscuro»
  se conservan explícitamente en la URL y en el código insertable de la vista previa.
- **Ficha:** HTML de Django con datos aprobados, fuente, licencias, horario, modalidad y descarga
  iCalendar. Comparte la marca, tipografía, colores y tema con Vue. Su mapa es una mejora Vue
  opcional sobre Django Templates, debajo del contenido y a ancho completo; se activa por botón,
  conserva la dirección y el enlace al mapa general si falta el build. La distancia desde la
  ubicación se calcula localmente y dibuja una línea discontinua, sin navegación por calles.
  La información práctica se agrupa en «Lo esencial»: fecha y hora local, zona de origen,
  modalidad, lugar, entradas y acciones. En escritorio acompaña a la imagen; hasta 800 px
  aparece antes de la imagen y la descripción. El título tiene una escala menor que la portada.
  Los estados cancelado, pospuesto y reprogramado incluyen un aviso explícito. «Datos y
  procedencia» revela las descargas JSON-LD, RDF e iCalendar y los derechos de cada componente;
  no presenta una licencia global sobre fotografías y textos.
- **Documentos:** lectura sencilla, navegación coherente y texto legal marcado como provisional
  cuando aún lo es.

## Movimiento y rendimiento

- La entrada de audiencias usa un desplazamiento corto y opacidad, con seis piezas como máximo.
- El relato usa scroll nativo sticky, solicitado explícitamente para esta sección, sin interceptar
  rueda ni tacto. Cuatro escenas distinguen formulario, revisión, mapa y encuentro. La cámara
  isométrica se acerca moderadamente (hasta 1.156); los bordes se pierden al entrar y regresan al
  salir. Ofrece selección de pasos y enlace para saltar la historia. Con movimiento reducido o
  menos de 650 px de alto abandona sticky y muestra las cuatro explicaciones en flujo normal.
- El carrusel continuo usa un único transform por requestAnimationFrame; las escenas usan
  transform y opacity, observadores y limpieza de listeners. No dependen de GSAP ni de WebGL.
- Las transiciones de hover y foco duran de 280 a 380 ms y usan
  `cubic-bezier(0.22, 1, 0.36, 1)`. El foco conserva su contorno de 3 px.
- Las secciones separan 80–112 px en escritorio y 48–64 px en móvil. Las piezas del collage
  mantienen un espacio visible de 12–20 px en las composiciones clave.
- Los estados de carga dependen de la red; no hay precargas de duración artificial.
- El carrusel y la agenda muestran un pequeño indicador de barrido sólo durante la lectura pública;
  permanece estático con movimiento reducido.
- `prefers-reduced-motion` conserva la composición estática y completa y elimina las
  transformaciones narrativas.
- Las imágenes de eventos se cargan con tamaño acotado, objeto completo y reemplazo SVG si fallan.
  No se usan bibliotecas de componentes React dentro de Vue. MapLibre y su worker son assets
  locales cargados bajo demanda; no se incluyen en el JavaScript inicial de la portada.

Verifica al menos 390×844, 768×1024 y 1440×900, además de teclado, tema claro/oscuro, filtros,
errores de API y ausencia de desbordamiento horizontal.

## Activos editoriales

- `frontend/src/assets/fragment-dance.webp`: atmósfera de danza heredada y pruebas locales.
- `frontend/src/assets/fragment-books.webp`: lectura.
- `frontend/src/assets/community-workshop.webp`: taller cultural.
- `frontend/src/assets/fragment-music.webp`: atmósfera de música heredada y datos DEMO locales.

Estas imágenes no son evidencia de eventos, sedes, fechas ni alianzas reales. Los tres registros
DEMO sólo existen en el entorno de desarrollo con `DEBUG=True`.

La licencia y procedencia de esos activos heredados necesitan un inventario verificable antes de
reutilizarlos como imágenes editoriales de producción. La etiqueta de licencia de un registro DEMO
no sustituye esa comprobación. Las nuevas ilustraciones de la interfaz son SVG/CSS originales.
