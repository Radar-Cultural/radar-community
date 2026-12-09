# Precisión de horarios al editar borradores

El formulario muestra minutos en `datetime-local`, mientras el API puede conservar segundos, microsegundos y un desfase explícito. Antes, guardar sólo el título reconstruía ambas fechas desde los minutos visibles. En la reproducción ficticia, `2027-03-10T19:00:33.123456+00:00` pasó a `2027-03-10T19:00:00Z` y generó una entrada `EventDateChange` sin que la persona editara el horario.

Al abrir un borrador se guarda en memoria de la pantalla el ID, la zona, los minutos mostrados y las cadenas originales de inicio y fin. Al guardar, cada fecha conserva su cadena exacta si coinciden ID, zona y minutos con ese borrador; las fechas cambiadas se convierten mediante Luxon y la validación existente. Cambiar sólo inicio conserva fin, y viceversa. Vaciar fin envía `null`. Cambiar de borrador, cancelar o guardar con éxito elimina la instantánea anterior. La vista previa usa el instante original cuando el horario visible no cambió, incluso durante la hora repetida por el fin del horario de verano.

## Comprobación

```bash
cd frontend
node --experimental-strip-types tests/draft-instants.test.mjs
pnpm typecheck
pnpm lint
pnpm format:check
pnpm build
```

Las seis pruebas cubren precisión de ambos extremos, cambio de uno solo, cambio explícito de zona, aislamiento entre borradores, fin vacío y borrador nuevo, ambos lados de una hora repetida y rechazo de una hora local inexistente o zona inválida. Las pruebas usan datos ficticios y no escriben en servicios o bases compartidas.

Un recorrido adicional montó el componente Vue real con Vite y Chromium locales y sustituyó únicamente las respuestas del API por datos ficticios. El mismo recorrido falló sobre el frontend anterior: un cambio de título envió `2027-03-10T19:00:00.000Z` en lugar del inicio con microsegundos. Pasó sobre el candidato: la petición PATCH conservó inicio y fin originales; en una segunda edición cambiar sólo inicio mantuvo fin intacto. No se usaron cuentas ni bases de datos compartidas. Este doble comprueba el payload del navegador; la integración con el historial `EventDateChange` se comprobó en la reproducción de línea base y requiere la verificación backend habitual del PR.

`datetime-local` sigue mostrando minutos. Si la persona cambia deliberadamente una fecha u hora, el nuevo instante se calcula desde esos minutos y puede perder los segundos de ese campo. Una hora ambigua introducida de nuevo se resuelve según Luxon; la conservación exacta del desfase sólo aplica al valor original sin editar. El servidor y el historial editorial no cambian.

## Reproducción en navegador

Con Vue/Django reales y una fila DEMO temporal se registraron inicio y fin con seis
decimales, el PATCH al cambiar sólo título y la fila nueva de EventDateChange. La
[baseline sanitizada](evidence/2026-12-09-draft-instants/real-baseline.json) muestra
el recorte a minutos y una entrada de historial; se restauraron todas las tablas,
incluida la secuencia interna de SQLite, sin reemplazar la base entera.

Un recorrido separado con Vue real y API FICTICIA falla con el componente anterior
y pasa con el candidato: el PATCH del título conserva ambos instantes; cambiar sólo
inicio conserva fin. Sin errores JS. No equivale a probar correo, producción o la
corrección de tarifas (#129). La validación conjunta con Django se registra por separado.
