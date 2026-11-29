# Actualización TEST: mapa, cuentas, imágenes e intercambio

## Alcance y versión

Entrega exclusiva de **test.radarcultural.mx**. Producción conserva
`20261129-verified-8006f58`, sus datos y configuración anteriores. El backend con
migraciones se activó como `20261129-luna-accounts-map-v3`; el pulido posterior del
mapa usa `20261129-map-polish-v4`, con backend idéntico byte por byte.
SHA256 del paquete v4: `e752b85776af3392537f82574aba7be93e70681f5bbfbdba48d8c73c1e727ac0`.

PR modulares integrados: [#38](https://github.com/Radar-Cultural/radar-community/pull/38),
[#41](https://github.com/Radar-Cultural/radar-community/pull/41),
[#45](https://github.com/Radar-Cultural/radar-community/pull/45),
[#46](https://github.com/Radar-Cultural/radar-community/pull/46),
[#47](https://github.com/Radar-Cultural/radar-community/pull/47) y
[#50](https://github.com/Radar-Cultural/radar-community/pull/50), con CI frontend y backend
correctos. Se usó el bypass de revisión expresamente autorizado por el propietario;
no se cambiaron reglas de protección ni se reescribieron ramas.

## Datos e imágenes

Catálogo público: **210 eventos = 200 importados de Artsdata + 7 de Luna + 3 existentes**.
El segundo lote aporta cien eventos distintos, sesenta ciudades de Canadá, 67 con
coordenadas de origen, veinte gratuitos y ochenta de pago. Se excluyeron URLs/identidades
ya importadas y se comprobaron derechos CC0 de hechos en siete distribuciones fuente.

Importación y publicación editorial real: **6.6553 s**; importación 2.6059 s,
CPU 4.7389 s, 9284 sentencias SQL, 2.9211 s SQL, máximo SQL 24.471 ms,
RSS máximo 69968 KiB. No representa una prueba de capacidad ilimitada.
[Lote revisado](../ops/event_imports/batches/2026-11-29-artsdata-next100.json) y
[evidencia de selección](../ops/event_imports/evidence/2026-11-29-next100/review-summary.json).

Se corrigieron seis imágenes originales de Luna con CC0, crédito y fuente explícitos.
Después se prepararon como WebP de calidad 92, máximo 2560 px, sin EXIF: 2348679 bytes
originales frente a 1478402 bytes WebP, **37.05 % menos en conjunto**. Una copia creció
ligeramente al conservar calidad; no se afirma reducción individual universal.
Las seis URL públicas respondieron 200 image/webp y OG usa la imagen del evento.
Los IDs, fechas, horarios, organizadores reales y recibos de origen permanecieron.

Los 200 eventos Artsdata auditados incluyen 177 referencias de imagen, sin licencia
reutilizable explícita en esos metadatos. No se aplicó CC0 de hechos a fotografías,
no se inventaron imágenes y no se borraron eventos sin foto. El seguimiento está en
[#49](https://github.com/Radar-Cultural/radar-community/issues/49). El preparador vigente
procesa sólo imágenes autorizadas; una revisión con imagen requiere WebP preparado.

## Navegador y descubrimiento

Brave de escritorio con perfil temporal: mapa nativo, clusters y alternativa 2D funcionales.
No se reprodujo el perfil personal del propietario y no se afirma una causa única.
Se verificaron fallos de worker/contexto WebGL y recuperación 2D, y fallo de teselas
con lista/puntos conservados. No se deshabilitaron Shields, CSP ni privacidad.

Revisión de 1440×900, 768×1024 y 390×844, claro/oscuro: radio geodésico de 500 km dentro
del encuadre, cantidad configurable 1–100, paginación, Ctrl+rueda en 2D y arrastre del
origen en ambos renderers, incluso sin activar colocación. Las consultas se disparan al
soltar; los clusters/lista representan esa página y sus filtros. No hay errores JS ni
desbordes en esos recorridos. La inspección visual corrigió el botón y el asa WebGL.

Los filtros excluyen eventos fuera de la ventana temporal o sin coordenadas; solicitar
100 no inventa puntos ni garantiza cien coincidencias. Una imagen de atmósfera y una
foto autorizada de evento se distinguen. Las teselas dependen de OpenStreetMap.

## Cuentas y Luna

TEST permite registro y perfil difusor, con sesión/CSRF, versiones vigentes y aceptación
separada de términos y aviso. Se guardan versiones/fechas sin imputar aceptaciones a
cuentas heredadas. Los datos del responsable se inyectan desde entorno privado; no hay
domicilios ni contraseñas en Git. Los avisos no se indexan. Producción sigue cerrada.

Brave aislado verificó registro 201, perfil difusor 200, logout 204 y login 200 con CSRF,
sin errores JS. En el dominio público se comprobó el formulario abierto y el login/logout
de la nueva cuenta administradora de Luna; no se crearon personas o eventos ficticios allí.

Luna tiene un administrador propio y siete enlaces como **publicadora**, conservando al
organizador real. Las credenciales están en un archivo privado del propietario; no son
una cuenta editorial de Radar ni un token del sitio. El pull público no necesita secretos
ni copiar cuentas de Luna. El timer propio de TEST consulta cada quince minutos y deja
las revisiones pendientes, sin autopublicación. Se ejecutó realmente: snapshot_revision=0,
cero recibos aprobados; un vacío no retiró las siete fichas existentes.

La nueva sección `/radar/`, navbar y widget público `/oleexport/widget/` están en
[Luna PR #2](https://github.com/sergio-rubin/luna/pull/2), integrado en main.
El propietario debe actualizar el despliegue de Luna y autorizar registros en su Admin.
No se declara esa nueva sección activa antes de observar su actualización. Un widget
muestra información; la alimentación usa los exports estables revisados, no el iframe.

Cloudflare Email Routing quedó enabled/ready, destino Gmail verificado y regla literal
info@radarcultural.mx hacia el correo del proyecto. No se envió un correo de prueba de
entrega. No hay catch-all nuevo, R2 ni reactivación del cron pausado de operaciones.

## Calidad, rendimiento y datos abiertos

- Suite final del backend: **303 pruebas PostgreSQL correctas**, dos exclusivas SQLite
  omitidas. Suite SQLite previa: 301 correctas y diez omitidas; focales posteriores de
  streaming/SEO correctos. Doce pruebas del corrector histórico de imágenes correctas.
- Migraciones desde vacío y clon heredado: **1262 filas originales en 49 tablas** sin
  cambios ni borrados; dos registros nuevos de migración. La activación real también
  verificó conservación antes del cambio de enlaces.
- Frontend: formato, lint, tipos y build correctos. Persiste el aviso conocido de tamaño
  del chunk MapLibre; se carga bajo demanda y existe alternativa 2D.
- HTTPS/Cloudflare: **16 lecturas con concurrencia dos, cero errores**, mediana 337.815 ms
  y máximo 688.92 ms. La muestra externa mezcla red/borde/origen; no demuestra capacidad
  máxima ni compara condiciones idénticas antes/después.
- Wikidata: consulta real y decisión editorial de Palais Montcalm Q3360900; sameAs visible
  en JSON-LD y RDF, con contenido original preservado. No se escribió en Wikidata.
- Sitio técnico en otro origen: widget y microdatos visibles, seis recorridos responsive
  sin errores. Extracción real de un evento sin SQL; JSON-LD conserva identidad/datos.
  `keywords` genera advertencia de conciliación, sin copiar categorías automáticamente.

Landing y portal entregan metadatos iniciales. OG de inicio usa nombre/logo; mapa utiliza
cartografía esquemática original. La API enlaza OpenAPI y ofrece llms.txt, platform.jsonld
y sitemap público. TEST mantiene robots Disallow / y noindex; MCP es una propuesta #42.
El [guion de 4:40](demostracion-reto.md) explica los tres métodos y sus límites.

## Próxima operación

Antes de otro gate/migración, detener sólo `radar-community-luna-sync-test.timer` y esperar
su servicio inactivo. Tras validar/activar, restaurar los flags autorizados de TEST y ese
timer; el activador estricto comprueba canales cerrados durante el mantenimiento.
No reutilizar el corrector histórico encima de las URL WebP ni configurar una segunda
fuente para los mismos UUID. Las copias del release y respaldos privados permiten revisar
lo desplegado sin reset/clean ni tocar los checkouts del servidor.

Créditos solicitados: Abigail Narcizo (@Abigail0546), frontend; Carlos Sotelo (@lakecg2),
apoyo parcial backend; @netobunobi, testing y DevOps. La asistencia de Codex no atribuye
estos commits nuevos a personas que no los hayan realizado.
