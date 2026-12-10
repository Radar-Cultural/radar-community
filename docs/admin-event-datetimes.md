# Precisión de fechas en Django Admin

El formulario de Admin mostraba sólo segundos al editar un evento o una actividad interna. En una reproducción local ficticia, publicar sin tocar la hora transformó `2027-03-10T19:00:33.123456Z` en `2027-03-10T19:00:33Z` y creó un `EventDateChange` que no correspondía a una edición deliberada.

`EventAdmin` y su inline de actividades usan ahora un widget de Admin que muestra `HH:MM:SS.ffffff`. Conserva el widget de fecha, la clase `vTimeField` y el JavaScript de atajos de Django. El cambio se limita a esos dos formularios; no altera el modelo, el API, las migraciones ni la lógica que registra cambios reales de inicio.

## Verificación

Las pruebas HTTP obtienen los cuatro campos de fecha/hora del evento y los cuatro de la actividad interna desde el HTML real de Admin, los envían como lo haría el navegador y comprueban los valores guardados. Cubren español, inglés, francés y portugués con la zona de Admin `America/Mexico_City`, distinta de UTC. Publicar sin cambiar fechas conserva los cuatro microsegundos y no crea historial. Cambiar intencionalmente el inicio registra exactamente un cambio con fecha anterior y nueva correctas. Un empleado sin permiso de publicación conserva la denegación al intentar editar un evento publicado. Las pruebas previas de Admin también envían tiempos sin fracción, que el formulario sigue aceptando.

```bash
cd backend
DEBUG=True .venv/bin/python manage.py test \
  apps.events.test_admin_datetime_precision apps.events.test_admin_http
.venv/bin/ruff format --check apps/events/admin.py apps/events/admin_widgets.py \
  apps/events/test_admin_datetime_precision.py
.venv/bin/ruff check apps/events/admin.py apps/events/admin_widgets.py \
  apps/events/test_admin_datetime_precision.py
```

La prueba focal falló antes del cambio: Admin devolvía `13:00:33` en vez de `13:00:33.123456` en los cuatro idiomas y el POST recortaba el fin. Pasó después. Esto verifica el HTML y el ciclo HTTP; el uso manual de los atajos del calendario y la presentación visual en un navegador quedan para QA de interfaz.

La zona de pruebas se activa explícitamente por caso, sin depender de la configuración
del equipo. El control local de nuevas y previas fue de5/5 en4,091s, con Ruff correcto.
La [reproducción real sanitizada](evidence/2026-12-09-admin-event-datetimes/real-baseline.json)
registra la omisión de fracciones en inputs y el historial falso al publicar el mismo
DEMO. El original de pruebas se restauró; la comprobación se hizo en un clon migrado.
La corrección Vue (#130) y la de tarifas (#129) mantienen PR independientes.

## Tabla de programa y reflujo

La comparación visual con el candidato anterior detectó un desborde de página previo
en escritorio: 1877/1440px. El widget de quince caracteres lo aumentaba a1957/1440px.
La tabla se conserva completa, pero `EventAdmin.Media` carga una regla local para
`#schedule_items-group` que limita su ancho y permite desplazamiento propio. No oculta
campos, no reduce la precisión ni afecta otros administradores o páginas.

La rama real sirve el asset200 y conserva DateTimeShortcuts: seis vistas390/768/1440
claro/oscuro sin desborde de página. El candidato combinado con ese CSS aplicado como
prueba visual también pasa y Tab alcanza verificación de sede y borrar. Ese ensayo
no acredita por sí solo la carga del archivo en el candidato combinado; su comprobación
final se registra en el PR después de integrar este ajuste localmente.
