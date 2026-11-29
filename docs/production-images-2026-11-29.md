# Producción: cincuenta eventos reales con imagen

El propietario autorizó expresamente la activación e importación en radarcultural.mx el
29 de noviembre de 2026. La selección contiene 41 eventos de Finlandia, seis de Taiwán,
uno de Francia y dos de México, procedentes de Helsinki Linked Events, el Ministerio de
Cultura de Taiwán, OpenAgenda/Bibliothèque de Bordeaux y Luna. No se presentan fotos de
archivo genéricas como fotografías del evento ni se inventan fechas o sedes.

## Datos e imágenes

[Lote sanitizado y adaptador](../ops/event_imports/production-images/README.md).
Cada registro conserva su identificador externo, anuncio original, hechos y evidencia de
licencia por imagen. Los 50 eventos usan 45 archivos diferentes porque algunas fuentes
reutilizan una misma fotografía. Las imágenes sin permiso verificable se descartaron.
Artsdata no aporta este lote: CC0 para hechos no basta para sublicenciar sus fotografías.

Preparación previa a publicación: HTTPS con origen revisado e IP pública fijada, límites
12 MiB/24 megapíxeles, imagen estática decodificable; WebP calidad 92, máximo 2560 píxeles,
sin ampliación ni EXIF. Se verificó el hash de cada binario antes de la transacción. Las
URLs locales sólo sirven imágenes referenciadas por eventos públicos. Los originales y
sus créditos siguen en la procedencia, aunque la imagen de presentación sea WebP.

## Servidor y preservación

Se reutilizó el artefacto inmutable `20261129-map-polish-v4`, SHA256
`e752b85776af3392537f82574aba7be93e70681f5bbfbdba48d8c73c1e727ac0`.
Su backend ya había pasado 303 pruebas PostgreSQL (dos omitidas por condiciones propias).
El activador aislado de producción se incorporó mediante PR #53, con CI verde y 37 pruebas
operativas. No se recompiló runtime diferente durante esta importación.

Antes de activar se respaldaron entorno y PostgreSQL y se migró un clon: las 185 filas
heredadas conservaron todos sus valores. La activación real verificó preservación de filas,
aplicó sólo operaciones aditivas y cambió los enlaces de producción. TEST conservó sus
enlaces y su base; no se alteraron servicios de otros proyectos ni el cron Cloudflare pausado.

El dry-run real validó 50 revisiones y revirtió la transacción. La aplicación publicó 50;
una repetición devolvió 50 sin cambios y cero revisiones nuevas. No se copiaron cuentas o
credenciales de TEST. Se habilitaron registro y perfil difusor con aviso aprobado, sesión,
CSRF y revisión editorial; las otras escrituras de integración permanecen cerradas.
Los informes con identificadores operativos y datos de acceso quedan privados fuera de Git.

Nginx valida su configuración antes de recargar: sólo el bloque de producción recibe
`robots.txt` y `llms.txt` del backend. El bloque TEST y los demás sitios permanecen intactos.
Cloudflare conserva el túnel y las reglas existentes, sin cambios DNS, R2 ni productos de pago.

## Créditos

Se conservan los créditos solicitados y visibles en GitHub: [Abigail Narcizo](https://github.com/Abigail0546)
por el frontend, [Carlos Sotelo](https://github.com/lakecg2) por participación en backend y
[netobunobi](https://github.com/netobunobi) por testing, DevOps y despliegues. Cada imagen
conserva además su propia atribución; estos créditos de equipo no sustituyen los de las fuentes.

## Dominio público y navegador

Se consultó producción a través de Cloudflare: catálogo HTTP 200, 50 resultados y todas
las 50 imágenes HTTP 200 con `image/webp` y firma RIFF. El catálogo completo respondió
en 475 ms en esta medición puntual; mediana de descarga por imagen 217 ms. No es una
prueba de carga ni una garantía de latencia. Las 50 respuestas de imagen sumaron
15 597 568 bytes (incluyen las imágenes repetidas entre eventos).

Brave de escritorio, con perfil de prueba y renderizado disponible: agenda, mapa y ficha
en 1440×900, 768×1024 y 390×844, claro y oscuro. Las 18 vistas no produjeron errores JS
ni desborde; se comprobó `naturalWidth > 0` para fotos visibles y el mapa alcanzó estado
listo. El OG de la ficha real utiliza su imagen WebP. Esta revisión no reproduce las
extensiones ni la configuración personal del usuario.

El filtro inicial de agenda cubre los próximos 30 días y muestra 48 eventos; dos sesiones
de Taiwán ocurren en enero y aparecen ampliando la ventana. La API sin ese filtro contiene
los 50. No se modificaron fechas para forzar su aparición en el filtro inicial.

`robots.txt`, `llms.txt` y sitemap públicos devuelven 200 con los tipos adecuados.
Registro y contribución aparecen habilitados en capabilities; integraciones y propuestas
nativas permanecen deshabilitadas. No se generaron usuarios ficticios en producción.
La evidencia HTTP/navegador sanitizada está en
[public-verification.json](../ops/event_imports/production-images/public-verification.json);
los datos públicos del responsable se omiten deliberadamente del informe versionado.
