# Revisión de mapa, widgets y ficha — 29 de noviembre de 2026

## Alcance y línea base

Solicitud: corregir el widget oscuro, revisar mapa y conexión real, aclarar las fichas y coordinar
el despliegue en ambos dominios sin commit ni push. La línea base de esta iteración se conserva
en `/tmp/radar-ui-followup-baseline/` (estado, diff y SHA-256); se preservan los cambios concurrentes.
La rama observada es `feature/back-front-update`; no se cambió de rama.

## Cambios propios de esta iteración

| Archivo | Cambio |
| --- | --- |
| `frontend/src/components/CulturalShape.vue` | Retirado únicamente el fondo blanco del motivo de artes visuales; geometría transparente en claro/oscuro. |
| `frontend/src/components/WidgetStudio.vue` | Explicación accesible del selector de tema, sin alterar el código generado ni su configuración. |
| `frontend/src/components/EventPage.vue` | Ficha Vue alternativa: jerarquía práctica, avisos de estado, saltos y descargas/derechos desplegables. |
| `backend/apps/events/templates/events/detail.html` | Misma jerarquía para la ficha canónica: imagen dentro del relato, información práctica al lado o antes en móvil, fecha separada de hora, acciones y datos/procedencia. El include de microdatos es del chat de backend. |
| `backend/apps/events/static/events/detail.css` | Título más contenido, retícula y orden móvil, acciones y disclosure. |
| `backend/apps/api/tests.py`, `backend/apps/events/test_public_pages.py`, `backend/apps/events/testing_html.py` | Dos expectativas de tarifas adaptadas a la misma entrada visible, mediante parser HTML de Django; conserva sanitización y excluye JSON-LD/ramas ocultas. |
| `docs/design-system.md` | Documentada la jerarquía y el tema independiente del widget. |
| `docs/ui-followup-2026-11-29.md` | Este reporte. |

Dependencias nuevas: **cero**. No se modificó el contrato ni el cliente de API para estos ajustes.
No se editaron AGENTS.md, Nginx, systemd ni Cloudflare desde este chat. La activación de producción
corresponde exclusivamente al chat de backend, con autorización del propietario.
Posteriormente el propietario autorizó expresamente en ese chat el push a main y CC-BY para
el código (mensajes humanos verificados). Ese cambio de alcance lo ejecuta el chat de backend;
este chat no realiza operaciones Git. El estado final debe distinguir esas acciones posteriores
de la petición inicial de desplegar sin commit ni push.

## Verificación local

- `pnpm format:check`, `lint`, `typecheck` y `build`: OK. Ejecutable
  `/home/sergio/.npm/_npx/1001bfa529cba458/node_modules/.bin/pnpm` (11.28.2).
- Build: advertencia de tamaño de MapLibre, cargado bajo demanda; no se añadió una dependencia.
  Preview del build compilado en 5191: mapa con nueve pines, widget oscuro con tres pines,
  worker y todos los assets solicitados 200, sin errores JS. Evidencia `followup-build.json`.
- A petición del chat de backend, corregidas dos expectativas antiguas de presentación detectadas por la suite completa del candidato: focales 2/2, módulos completos 44/44 y Ruff OK. El helper no combina entradas distintas ni usa JSON-LD oculto.
- Django `check`: OK. 28 pruebas de exports/microdatos, eventos complejos, imágenes sociales
  y resolución de assets: OK, después del include nuevo del backend. No equivale a la suite completa.
- Chromium local: ficha Django, fallback Vue, generador, widget en lista/tarjetas/mapa, a
  1440×900, 768×1024 y 390×844, claro/oscuro y movimiento reducido. Sin desborde ni errores JS.
- Ficha: JSON-LD, RDF e ICS respondieron 200 con tipos correctos; fechas en la zona del visitante
  y zona original identificada. Imagen sin recorte; información práctica antes de ella hasta 800 px.
- Widget: URL del iframe y código generado coinciden. Oscuro explícito permanece oscuro;
  automático sigue el sistema. El cambio del tema general no cambia una configuración del widget.
- Mapa general: nueve pines de la API local existente (sólo lectura), búsqueda geolocalizada,
  filtro de radio/fecha, colocar punto, arrastre, centro visible, modal, Escape y restitución de foco.
  Error de red inducido, reintento y resultado vacío comprobados. El mapa del widget muestra pines.
- Mapa de ficha: carga por botón, pin, cambio de tema y distancia local (107.3 km en esta prueba,
  geolocalización simulada del navegador, no ubicación de una persona). Es línea recta, no ruta.
  Una captura mostró el aviso de teselas fallidas: el proveedor externo puede fallar parcialmente;
  los pines, la dirección y la lista permanecieron disponibles. No se afirma disponibilidad continua.
- Ejemplo técnico de iframe entre puertos 5176 y 5175, orígenes distintos, seis combinaciones:
  GET real del catálogo 200, tres registros DEMO, sin errores JS ni desborde interno. Se rotula
  prueba local, no socio ni alianza. No se publicaron datos DEMO en producción.

Evidencia: `/tmp/radar-ui-evidence/followup-*.png` y JSON de revisión, mapas, interacción,
iframe entre orígenes y contraste. La revisión no utiliza cuentas personales ni secretos visibles.

## Contraste calculado

WCAG: luminancia sRGB y `(Lclara + .05)/(Loscura + .05)`. Texto nuevo y controles usan los
siguientes pares (sin texto sobre fotografías). Todos superan 4.5:1.

| Tema | Texto | Fondo | Relación |
| --- | --- | --- | --- |
| claro | `#121116` | `#faf8f5` | 17.73:1 |
| claro | `#504b55` | `#faf8f5` | 7.99:1 |
| claro | `#6b1536` | `#faf8f5` | 11.09:1 |
| claro | `#121116` | `#ffffff` | 18.79:1 |
| claro | `#504b55` | `#ffffff` | 8.47:1 |
| claro | `#6b1536` | `#ffffff` | 11.76:1 |
| oscuro | `#f7f5f0` | `#0b0a0f` | 18.11:1 |
| oscuro | `#cbc5ce` | `#0b0a0f` | 11.66:1 |
| oscuro | `#ffb5ae` | `#0b0a0f` | 11.72:1 |
| oscuro | `#f7f5f0` | `#16141d` | 16.73:1 |
| oscuro | `#cbc5ce` | `#16141d` | 10.78:1 |
| oscuro | `#ffb5ae` | `#16141d` | 10.83:1 |
| ambos | `#ffffff` | `#6b1536` | 11.76:1 |
| ambos | `#f7f5f0` | `#6b1536` | 10.79:1 |

## Geometría observada

Ficha canónica DEMO taller, rectángulos medidos por Chromium; ambos temas coinciden. No
intersección del título con imagen o información práctica. Valores en píxeles CSS (x, y, ancho, alto).

| Viewport | Título | Información práctica | Desborde horizontal |
| --- | --- | --- | --- |
| 1440×900 | 32, 235, 723, 69 | 934, 398, 474, 879 | No |
| 768×1024 | 20, 209, 428, 41 | 20, 337, 728, 822 | No |
| 390×844 | 20, 197, 350, 81 | 20, 448, 350, 866 | No |

La altura depende de entradas, dirección y modalidad; el documento conserva desplazamiento vertical.

## Copy añadido o reorganizado

| Archivo | Texto | Uso |
| --- | --- | --- |
| WidgetStudio.vue | El tema del widget es independiente de esta página. «Del dispositivo» sigue la preferencia del sistema; elige «Oscuro» para mantenerlo oscuro en tu sitio. | Ayuda enlazada al selector mediante aria-describedby. |
| EventPage.vue y detail.html | Para planear tu visita / Lo esencial / Cuándo / Termina / Dónde | Jerarquía práctica; sustituye títulos/etiquetas anteriores. |
| Ambos | En esta ficha / Sobre el evento / Programa / Ver ubicación | Saltos dentro de la ficha; sólo aparecen cuando hay datos. |
| Ambos | Evento cancelado. Consulta la fuente para conocer las indicaciones de quien organiza. | Aviso condicional. |
| Ambos | Evento pospuesto. La fecha puede cambiar. Confirma la información en la fuente antes de planear tu visita. | Aviso condicional. |
| Ambos | Nueva fecha. Esta ficha muestra el horario actualizado; las fechas anteriores se conservan más abajo. | Aviso condicional de reprogramación. |
| Ambos | Nueva fecha / Última fecha registrada / Zona del evento | Etiquetas de horario según estado. |
| Ambos | Ver mapa del lugar ↗ / Confirmar en la fuente ↗ | Acciones con datos existentes. |
| Ambos | Datos y procedencia / Consulta los datos estructurados de esta ficha y conserva su fuente al reutilizarlos. | Disclosure secundario. |
| Ambos | JSON-LD ↓ / RDF ↓ / iCalendar ↓ / Texto: / Imagen: | Descargas y atribución. |
| Ambos | Permiso registrado; consulta las condiciones de la fuente. / Condiciones de reutilización ↗ / La disponibilidad pública no concede una licencia común sobre todas las fotografías y descripciones. | Derechos por componente. |
| detail.html | Tu hora local (…) / Consultar esta entrada ↗ | Zona del visitante y enlace propio de la tarifa. |

No se inventaron eventos, fechas, cifras públicas, fuentes ni alianzas. La lista de precios y sus
rótulos de disponibilidad proceden del contrato existente; una agrupación no combina entradas.

## Comprobación manual pendiente

En 1440×900, 768×1024 y 390×844, claro y oscuro:

1. Abrir una ficha real desde agenda/mapa; leer fecha local, zona original, lugar, modalidad y entrada.
2. En móvil, comprobar que Lo esencial precede a imagen y descripción; foto completa y enlaces libres.
3. Abrir mapa, zoom y pantalla completa; permitir o denegar ubicación, comprobar distancia y aviso.
4. Generar widget oscuro; aplicar configuración, copiar código e insertarlo en el sitio destinatario.
   Probar también claro y automático con la preferencia del sistema y confirmar enlaces/fuentes.
5. Recorrer con Tab, activar enlaces y disclosure; abrir/cerrar modal con Escape y confirmar foco.
6. Activar movimiento reducido, zoom al 200% y comprobar lectura y controles sin ocultaciones.
7. Revisar con lector de pantalla real; aquí se comprobaron semántica/foco, no una sesión humana de NVDA/VoiceOver.

## Despliegue y verificación pública de test

**29 de noviembre de 2026:** el chat de backend confirmó la activación del artefacto
`20261129-coafina-test-final` exclusivamente en **https://test.radarcultural.mx**. Según ese
operador, las migraciones y la conservación de filas pasaron; producción quedó intacta por el
último alcance coordinado. Este chat no ejecutó cambios de servidor, commit ni push.
La activación en el dominio principal no se declara realizada.

Se verificó la interfaz pública después de la activación, sin interceptar ni sustituir la API:

| Viewport | Temas | Agenda, mapa, ficha y widgets | Desborde / errores JS |
| --- | --- | --- | --- |
| 1440×900 | Claro y oscuro | OK | Ninguno |
| 768×1024 | Claro y oscuro | OK | Ninguno |
| 390×844 | Claro y oscuro | OK | Ninguno |

- Catálogo público: HTTP 200, **110 eventos** al comprobarlo. Backend informó de siete eventos
  reales importados de Luna y la conservación de los 103 anteriores; no se usaron DEMO locales.
- Mapa general móvil: 12 entradas y pines; Enter abre el modal, Escape lo cierra y devuelve el
  foco. Consulta pública `nearby` por coordenadas: 200. Sin desborde horizontal.
- Widget: el SVG del encabezado ya no contiene el rectángulo blanco; tema explícito correcto
  dentro del iframe en las seis combinaciones. Vista previa y código coinciden. Widget de mapa:
  cinco pines con la configuración probada, carga correcta. Ningún fallo HTTP inesperado ni
  de teselas en esta auditoría pública (el 403 de sesión anónima es esperado y se maneja).
- Ficha real `acercandose-al-mundo-laboral`: información práctica legible y antes del relato
  en móvil; fuente, entrada y acciones separadas. Con visitante simulado en `Europe/Paris`,
  el reloj coincide con el instante del API y conserva la indicación de origen
  `America/Mexico_City`. No se modificó el horario del evento.
- JSON-LD, RDF e iCalendar: HTTP 200 y Content-Type correcto. «Condiciones de reutilización»
  enlaza a la URL real de CC0. El contexto `description_license_url` procede del helper
  semántico; no se presupone un campo inexistente en Event.
- Mapa de ficha: pin visible y distancia local calculada con geolocalización simulada de prueba;
  se identifica como línea recta. Sin error JS. Esa posición no representa una ubicación personal.

Se inspeccionaron capturas superiores de ficha/generador y de la vista previa, además de las
capturas del recorrido. Evidencia local: `public-ui-followup.json`, `public-visual-top.json`,
`public-detail-interaction.json`, `public-map-interaction.json` y `public-*.png`, bajo
`/tmp/radar-ui-evidence/`. Las hojas `public-detail-top-sheet.jpg`, `public-widget-top-sheet.jpg`
y `public-widget-preview-sheet.jpg` reúnen los seis tamaños/temas revisados.

Observación editorial sin ampliar esta entrega: algunos resúmenes importados incluyen instantes
ISO y texto de registro de la fuente. Se preservaron como datos originales; el bloque práctico
sí presenta fecha y hora legibles. Las agrupaciones pueden conservar una fecha de inicio pasada
cuando tienen sesiones futuras, conforme al contrato; no se inventó otra fecha para sus tarjetas.

No se comprobó una sesión humana de lector de pantalla, zoom real al 200% ni todos los dispositivos
físicos. No se afirma una nueva versión pública en radarcultural.mx ni cumplimiento AA global.
La licencia y la integración posterior de commits/PRs se gestionan desde el chat de backend con
la nueva autorización humana verificada; no se deben confundir con la restricción inicial.
