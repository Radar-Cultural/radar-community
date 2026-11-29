# Imágenes originales de Luna, sólo TEST

Corrección editorial observada el 29-11-2026: seis ImageObject de Luna declaran CC0,
crédito y fuente; se comprobaron respuestas image/jpeg. El archivo sanitizado contiene
únicamente las seis referencias públicas necesarias, nunca cuentas ni el export original.
SHA256: c72301ba4d5e4eae0b87a6ef191ad481efac0c12029a951096d19931bd26ead5.

`apply_reviewed_luna_images.py` conserva IDs, programación y hechos de la ficha y exige
origen, PostgreSQL :55433 y BD radar_community_test exactos. El modo inicial es dry-run;
`--apply` requiere personal editorial y crea auditoría. Las uniones nullable se bloquean
sólo mediante `select_for_update(of=('self',))`. No usar en producción.

Esta corrección inicial ya se aplicó y después las seis referencias se convirtieron a
WebP con el comando vigente `prepare_event_images`. El script histórico rechaza sustituir
una imagen distinta, por lo que no debe repetirse encima de las URL WebP como si fueran
las originales. El proceso vigente reutiliza la caché y no altera los recibos de origen.

Pruebas sin datos operativos:

```bash
DEBUG=True backend/.venv/bin/python backend/manage.py test ops/event_imports/luna-reviewed-images
```

Doce pruebas correctas; guardas, auditoría, preservación y rechazo de lotes manipulados.
La prueba PostgreSQL y la aplicación real se registran en el informe de la entrega.
