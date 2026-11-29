# Importación factual Luna: exclusivamente test

Preparación local revisada: 7 eventos reales, 4 actividades internas reales en la Temporada de
Música de Cámara 2026. Se conservaron los instantes originales: sólo se expresan con el offset
verificado de America/Mexico_City para sus direcciones explícitas de Puebla/México. Hay dos
registros vigentes/futuros y cinco históricos o con final desconocido; no se cambian las fechas
para aparentar programación futura.

El exportador NUEVO `https://luna.alf4.org/oleexport/v1/events.json?page_size=100` respondió 200
con `items=[]`, `next=null` al comprobarlo. No se inventaron aprobaciones ni eventos v1.
El lote separado procede del catálogo factual público capturado por root en `all.json` (15
registros), cuya metadata declara CC0 y remite a /licencias-y-datos/. Las 7 fichas canónicas
HTTPS devolvieron 200 y sus JSON-LD embebidos confirmaron fechas; los enlaces JSON-LD por UUID
del feed devolvieron 404. La temporada conserva las 4 sesiones reales, incluida la futura.

No se copian descripciones fuente, imágenes, nombres de usuario, credenciales ni perfiles.
Los organizadores son las atribuciones institucionales públicas de esos siete registros.
Los textos son redacción factual ORIGINAL de Radar; publicar requiere que el editor confirme
sus derechos y la liberación CC0 de esa redacción. No existe permiso implícito sobre imágenes.
8 registros se excluyeron por pago/ofertas incompletas o por dirección insuficiente.

## Archivos

- batch.jsonld: siete eventos y cuatro sesiones internas, con IDs `urn:uuid` de origen estables.
- source.json: fuente explícita `luna-reviewed-puebla`, derechos y evidencia por campo.
- preparation-report.json: selección, descarte, fechas originales/locales y procedencia.
- import_reviewed_luna_test.py: herramienta aplicada por el responsable del despliegue sólo en test,
  tras simulación y revisión. Usa los servicios reales configure_source/collect/review.

El script sólo admite PostgreSQL, NAME exacto `radar_community_test` y FRONTEND_ORIGIN exacto
`https://test.radarcultural.mx`. No necesita red ni SSH. Habilita HARVESTING sólo dentro de su
proceso. No cambia .env, banderas públicas, permisos, cuentas, frontend ni las otras instancias.

Primero copiar este directorio al servidor y ejecutar con el Python del release de TEST y
sus variables privadas ya cargadas por el procedimiento de operación. No copiar secretos aquí.

```bash
RUTA_PYTHON_TEST /RUTA_PRIVADA/import_reviewed_luna_test.py \
  --backend /RUTA_BACKEND_TEST --actor radar_admin_test --dry-run \
  --reviewed-publish --reason 'Lote factual, derechos, fechas y programa revisados por el propietario.' \
  --report /RUTA_PRIVADA/luna-plan.json
```

La simulación ejecuta el flujo completo en una transacción y hace rollback. El informe dice
`applied:false` y sus UUID nuevos son proyectados. Revisar que haya siete filas, cuatro sesiones,
ninguna cuarentena/conflicto y ningún cambio de fechas ni de los eventos preexistentes.

Tras revisar el lote y la simulación, para aplicar la publicación explícitamente:

```bash
RUTA_PYTHON_TEST /RUTA_PRIVADA/import_reviewed_luna_test.py \
  --backend /RUTA_BACKEND_TEST --actor radar_admin_test --apply \
  --reviewed-publish --reason 'Lote factual, derechos, fechas y programa revisados por el propietario.' \
  --report /RUTA_PRIVADA/luna-applied.json
```

Sin `--reviewed-publish`, sólo se guardan propuestas privadas. Sin `--apply`, siempre se revierte.
El editor debe tener permisos de configuración/recopilación/revisión y publicación. Un Source
existente diferente o desactivado se rechaza; no se reemplaza su autorización. Repetir el mismo
archivo reutiliza el Source/Record y omite revisiones idénticas, preservando UUID y ediciones.
Si ya existen eventos con esas URLs fuera de este Source, o llegó otro archivo/revisión, se
aborta para reconciliación manual. Una revisión rechazada no se fuerza. Las guardas y el flujo
no hacen respaldo ni despliegue; root conserva el procedimiento de migración/respaldos aparte.
