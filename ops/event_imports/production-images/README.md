# Cincuenta eventos con imágenes: producción

Lote editorial solicitado y autorizado por el propietario el 29 de noviembre de 2026.
Incluye 41 eventos de Finlandia, seis de Taiwán, uno de Francia y dos de México.
No representa una distribución mundial uniforme. Se descartaron registros sin imagen,
licencia comprobable, fechas válidas o información suficiente de admisión.

`2026-11-29.reviewed.json` conserva los hechos originales en Schema.org, identificadores,
anuncio original, evidencia de licencia y crédito por imagen. SHA256:
`86a5423937f916522d0e0961a76b34b5a674a5e1ca57c4a418fcbbc07c494cd3`.
Las coordenadas desconocidas permanecen vacías; las existentes se redondean a seis
decimales. El programa de Luna conserva sus cuatro entradas. Codificar espacios y
caracteres Unicode en una URI no cambia la fotografía de origen.

Fuentes: Helsinki Linked Events (metadatos de licencia CC BY de cada imagen), Ministerio
de Cultura de Taiwán ([dataset](https://data.gov.tw/en/datasets/6478),
[OGDL 1.0](https://data.gov.tw/license), cláusula 4.2 compatible con CC BY 4.0),
OpenAgenda/Bibliothèque de Bordeaux (imagen declarada CC0) y Luna (imágenes CC0).
La licencia de datos de una fuente no se presume como licencia de cualquier fotografía.
Los registros de este lote documentan la evidencia específica; los archivos brutos con
contactos de terceros no se incluyen en Git.

Las 50 fichas usan 45 imágenes originales distintas: algunos anuncios comparten la misma
fotografía en origen. Descargas HTTPS acotadas a proveedores revisados, sin redirecciones,
con resolución de IP pública y verificación de tipo/tamaño. Conversión WebP quality=92,
máximo 2560×2560, sin ampliar imágenes pequeñas ni conservar EXIF. Los binarios quedan
fuera de Git y se verifican por hash antes de la transacción editorial.

El adaptador administrativo sólo permite PostgreSQL local :55433, base
`radar_community_prod`, origen `https://radarcultural.mx` y `DEBUG=False`; requiere actor
editorial autenticado. No abre escrituras anónimas. Reutiliza parser JSON-LD, normalización,
revisiones, moderación y publicación existentes. Atribuye derechos por imagen mediante
una copia de configuración durante normalización; no altera la versión de fuente entre
registros ni presenta estos proveedores como exportaciones nativas de Luna.

Primero se ejecuta sin `--apply` (rollback completo), después se aplica una transacción
con las 50 revisiones aprobadas por esta selección del propietario. Una repetición conserva
identidades y devuelve 50 sin cambios; no sobrescribe ediciones posteriores. El informe
con IDs operativos queda privado. No copia usuarios, claves ni datos de TEST.

Validación aislada: 50 publicaciones con imagen, rollback sin filas y repetición sin
duplicados; evidencia en `isolated-validation.json`. Pruebas de guardas sin red:

```bash
python -m unittest discover -s ops/event_imports/production-images -p 'test_*.py'
```

Aplicación operativa (rutas y actor reales sólo en el servidor):

```text
import_reviewed.py BATCH --sha256 SHA --actor EDITOR --backend BACKEND --report PRIVATE_REPORT
import_reviewed.py BATCH --sha256 SHA --actor EDITOR --backend BACKEND --report PRIVATE_REPORT --apply
```

## Reproducción autorizada en TEST (#59)

La petición posterior permite `--target test` de forma explícita; el valor por defecto
sigue siendo producción. El selector exige su BD, puerto y origen exactos, con doble
verificación SQL. No cambia las guardas de un destino al otro por inferencia. El lote y
sus hashes se conservan: sólo cambian las URL locales de presentación por instancia.

Un origen con barra final se considera equivalente sin reconfigurar la fuente. La identidad
es `(source, external_id)`; varios anuncios pueden compartir una URL de colección, por lo
que esa URL no se usa como clave única. Si pertenece a registros ajenos a la fuente, se
detiene para revisión. Los dos eventos Luna existentes conservaron sus IDs; se añadieron
48 y TEST pasó de 210 a 258 publicaciones. Dry-run y repetición: 50 revisados, repetición
50 sin cambios. Se respaldó PostgreSQL antes de aplicar y no se copiaron usuarios.
