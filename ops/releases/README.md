# Paquetes y conservación de datos de Radar

Las herramientas build_snapshot, verify_snapshot y verify_existing_rows preparan y verifican
artefactos y conservación de filas; no activan servicios ni escriben en PostgreSQL. El preparador
remoto se describe por separado abajo. Ninguna sustituye la autorización ni las comprobaciones
de despliegue de `AGENTS.md`.

## Congelar un build revisado

Después de terminar las comprobaciones de backend y frontend, elegir un identificador
nuevo y una carpeta de salida fuera de `backend/` y `frontend/dist/`:

```bash
python ops/releases/build_snapshot.py \
  --repository "$PWD" \
  --output /tmp/radar-release-review \
  --release-id radar-20261129-review
```

Produce un `.tar.gz` y su `.manifest.json`, sin sobrescribir artefactos anteriores.
El JSON de salida contiene el SHA256 de ambos. El paquete mantiene `backend/` y
`frontend/dist/`; también incluye `manifest.json` con SHA256, tamaño y modo de cada
archivo. Conserva los archivos de código presentes aunque aún no tengan commit;
no incluye metadatos de Git. No ejecuta ni reconstruye el frontend.

Se comprueban el contenido y los metadatos de cada archivo antes de copiar, durante
su lectura y de nuevo tras copiar todo el árbol. Una edición, incorporación, retirada
o sustitución detectada aborta el paquete. Después se comprueba la copia congelada y
se publica el archivo sin sobrescritura. La copia puede verificarse y probarse aunque
el repositorio de trabajo cambie después. El archivo final es de sólo lectura, no un
archivo con el atributo del sistema de archivos `immutable`.

Quedan fuera `.env*`, SQLite y sus archivos auxiliares, entornos virtuales, cachés,
Git, directorios de credenciales, dependencias de Node, `staticfiles`, subidas/media,
logs y respaldos locales. Se rechazan enlaces simbólicos y archivos especiales
seleccionados y contenido con cabeceras de claves privadas. Las exclusiones no son
un detector universal de secretos escritos arbitrariamente dentro del código;
revisar el manifiesto y el código antes de transferirlo. No trasladar el `.env`
local: la configuración de cada instancia permanece fuera del paquete.

Antes y después de transferir el artefacto, verificarlo sin extraerlo ni ejecutarlo,
usando el SHA256 observado al crearlo:

```bash
python ops/releases/verify_snapshot.py \
  --archive /tmp/radar-release-review/radar-20261129-review.tar.gz \
  --manifest /tmp/radar-release-review/radar-20261129-review.manifest.json \
  --expected-sha256 SHA256_OBSERVADO_AL_CREAR_EL_PAQUETE
```

Se exigen miembros regulares, rutas seguras y coincidencia exacta entre archivos,
manifiesto interno y externo, tamaños, modos y hashes. El verificador no extrae
archivos. Un hash demuestra identidad del artefacto, no que se haya probado: las
pruebas finales deben correr sobre ese mismo paquete congelado.

## Gate de conservación de PostgreSQL

Usa Python con `psycopg` del entorno del backend. Primero ejecutar sobre una copia
nueva y aislada de la base existente y revisar manualmente los conteos de eventos,
usuarios y demás tablas esperados. Sólo después repetir en la base real autorizada.
Los dos pases de cada comprobación deben usar **la misma base y el mismo nombre**.

Preparar `RADAR_RELEASE_DSN` mediante el mecanismo protegido de la operación; no
poner la contraseña en argumentos, historial, archivos de este repositorio ni logs.
También puede usarse un servicio/libreta `.pgpass` protegidos y un DSN sin contraseña.
El nombre de base debe tener prefijo `radar_` o `test_radar_` y coincidir exactamente
con `--allow-database`; no hay nombres predeterminados ni comodines.

```bash
# RADAR_RELEASE_DSN ya está disponible de forma protegida en el entorno.
backend/.venv/bin/python ops/releases/verify_existing_rows.py capture \
  --snapshot /tmp/radar-pre-migration.sqlite3 \
  --allow-database radar_release_clone

# Ejecutar y revisar las migraciones por el procedimiento de despliegue autorizado.

backend/.venv/bin/python ops/releases/verify_existing_rows.py compare \
  --snapshot /tmp/radar-pre-migration.sqlite3 \
  --allow-database radar_release_clone
```

`capture` crea un ledger nuevo con permisos `0600`, sin sobrescribirlo. Sólo guarda
metadatos de esquema y hashes, sin filas originales ni valores de claves primarias.
`compare` lo abre en lectura y trabaja en una copia temporal privada; el baseline
puede reutilizarse. Una captura interrumpida no se considera completa.

Cada paso abre una transacción PostgreSQL `REPEATABLE READ READ ONLY`, fija las
opciones de representación y calcula SHA256 en PostgreSQL. El rol necesita lectura
de todas las tablas; si RLS ocultase filas, la consulta falla en vez de aceptar un
subconjunto. Sólo hashes cruzan la conexión. Las filas se recorren por cursor de
servidor de 1.000 elementos y el índice de comparación vive en disco; el volumen de
datos no se carga completo en memoria. El disco debe tener espacio para el ledger
original y una copia de trabajo. No instala extensiones. Requiere SHA256 integrado
en PostgreSQL; la validación operativa se hace con la versión del servidor de Radar.

Se conservan tabla, nombre/tipo de cada columna original, PK original y contenido de
**todas** las filas existentes. Las columnas nuevas no entran en el hash de una fila
original. Nuevas tablas, columnas y filas están permitidas. Las tablas sin PK se
comparan como multiconjuntos: deben seguir existiendo todas las copias originales.
Las tablas particionadas/heredadas se leen con `ONLY` y cada tabla física se captura
por separado para no duplicar filas. Las tablas extranjeras provocan un error: no se
puede garantizar una instantánea de su origen remoto.

No se excluyen `django_migrations`, tipos de contenido, permisos, usuarios, sesiones
ni snapshots de descubrimiento. Una limpieza o escritura concurrente legítima
también falla si cambia o borra una fila original. Programar una ventana breve sin
esas escrituras; no ocultar sus diferencias. El gate verifica datos de tablas y
tipos/PK, no reemplaza el examen de migraciones, índices, permisos, secuencias,
funciones ni configuración. `added` cuenta filas nuevas en tablas originales;
`new_tables` cuenta tablas nuevas sin recorrerlas durante la comparación.

La salida contiene sólo nombres técnicos, conteos y hashes. Código de salida `0`
significa conservación comprobada; `1`, diferencias; `2`, error de ejecución. No se
imprimen DSN, filas, valores de PK ni diagnósticos del driver que pudieran incluir
credenciales. Si falla, detener el despliegue y revisar la causa; la herramienta no
ejecuta rollback ni restaura o elimina datos.

## Pruebas locales sintéticas

```bash
python -m unittest discover -s ops/releases -p 'test_*.py' -v
backend/.venv/bin/ruff check --config backend/pyproject.toml ops/releases
backend/.venv/bin/ruff format --check --config backend/pyproject.toml ops/releases
```

Estas pruebas no usan servidor, red ni bases de la aplicación. Cubren exclusiones,
ediciones concurrentes, enlaces, manipulación de artefactos, adiciones permitidas,
cambios/borrados rechazados y multiplicidades de tablas sin PK. La prueba real del
SQL y de las migraciones sobre una copia PostgreSQL sigue siendo un paso separado.

## Preparación remota inactiva

`prepare_candidate_remote.py` se ejecuta explícitamente como root en el servidor autorizado.
Verifica hashes, extrae un ID de release NUEVO y prepara venvs de dependencias públicas,
legibles por los usuarios de servicio, con logs privados. Crea exclusivamente un rol y base
nuevos con prefijo `radar_goal_validation_` en el clúster dedicado Radar, puerto 55433.
El entorno y sus secretos se guardan en `/var/lib/radar-community/validation/<id>/` con
permisos privados. No imprime credenciales, no cambia symlinks activos, no reinicia servicios
ni modifica bases de producción/test. Se niega a sobrescribir candidatos o bases existentes.

La prueba del 29 de noviembre creó un candidato inactivo y un clon nuevo de la BD test. En
ese clon se observaron 37 tablas originales y 688 filas originales conservadas sin cambios
ni borrados tras la migración inicial, ocho tablas nuevas y 103 eventos preservados.
Ese resultado pertenece al candidato inicial de integraciones/propuestas; no acredita futuras
migraciones, que deben repetir el gate. Los dos servicios activos continuaron en su release anterior.

## Activador remoto preparado: exclusivamente test

### Conservar funcionalidades ya habilitadas en TEST

El modo predeterminado sigue exigiendo funcionalidades cerradas. Si TEST ya tiene registro,
contribuciones u otras capacidades habilitadas, no se deben apagar para superar ese control.
El operador puede añadir **ambos** argumentos al plan y a la activación:

```text
--only-test --preserve-existing-feature-flags
--expected-test-environment-sha256 SHA256_DEL_ARCHIVO_TEST_INSPECCIONADO
```

El hash corresponde a los bytes completos de `/etc/radar-community/test.env`, calculado en el
servidor sin mostrar su contenido. Se rechaza un hash ausente, inválido o distinto, incluso
si sólo cambió un comentario. Este modo no admite producción, DEBUG ni el módulo institucional
privado. No habilita flags: conserva los nueve valores existentes, valida sus booleanos y
comprueba que Django y las capacidades públicas coincidan. Sólo cambia STATIC_ROOT; secretos,
datos legales y demás líneas permanecen idénticos. El plan muestra el hash y los booleanos,
no el contenido privado. Un plan válido no acredita por sí solo pruebas, respaldo o activación.

La ventana de TEST contempla exactamente `clean-test`, `luna-sync-test`, `reminders-test` y
`organization-requests-test`. Sólo pausa sus timers activos, espera sus servicios en curso
incluso si el timer ya estaba inactivo, y restablece los timers que pausó. Un timer TEST nuevo
activo o un timer cambiando de estado aborta para revisión. No modifica timers de producción,
de otras aplicaciones ni el backup compartido; conserva su guarda de proximidad/actividad.

Regresión #135: nueve pruebas nuevas y 46 pruebas locales de herramientas pasan. La fuente
anterior fallaba los casos nuevos de flags, hash, alcance y timers. CI ejecuta ahora el mismo
conjunto, Ruff y formato desde el job backend. Son pruebas sintéticas de operación: no
demuestran entrega de correo/push, restauración real ni un despliegue ejecutado.

`activate_candidate_remote.py` se ejecutó con autorización el 29 de noviembre para
`20261129-coafina-test-final`; véase [estado y evidencia](../../docs/test-release-2026-11-29.md). El alcance vigente exige `--only-test` tanto para plan como para activación.
Sin ese selector la CLI aborta antes de leer configuración. No lee el entorno ni consulta la
base de producción; nunca modifica su unidad, frontend, estáticos o entorno. El enlace global
`/opt/radar-community/current` se conserva y su destino se comprueba durante la operación.

Se ejecuta como root en la Raspberry autorizada con Python del candidato que incluya `psycopg`,
y los dos verificadores de esta carpeta al lado. El mismo artefacto debe haber pasado antes
las pruebas finales y el gate sobre un clon PostgreSQL con filas heredadas. Plan de sólo lectura:

```bash
sudo /opt/radar-community/releases/ID_REVISADO/dev-venv/bin/python \
  /RUTA_REVISADA/activate_candidate_remote.py --only-test \
  --archive /RUTA_PRIVADA/ID_REVISADO.tar.gz \
  --manifest /RUTA_PRIVADA/ID_REVISADO.manifest.json \
  --sha256 SHA256_REVISADO --release-id ID_REVISADO \
  --expected-current 20261129-verified-8006f58
```

Los IDs cumplen `20[0-9]{6}-[a-z0-9-]{1,60}`. El plan verifica el paquete, sus archivos extraídos,
el venv preparado, la unidad test y el plan de migraciones de **radar_community_test :55433**.
No crea enlaces, dumps o ledgers ni ejecuta migraciones. Devuelve `instances.test.plan_sha256`.
Después de revisar ese plan y el clon, el operador añade, en un paso separado,
`--apply --approved-plan-test HASH_TEST`. No incluir DSN, contraseñas o secretos en argumentos.

El aislamiento es persistente: test usa `/opt/radar-community/instances/test/current` y sólo
su unidad recibe `/etc/systemd/system/radar-community-test.service.d/90-radar-test-release.conf`.
El drop-in cambia WorkingDirectory y ExecStart hacia ese enlace; conserva todos los argumentos
Gunicorn y exige el bind 127.0.0.1:8211, un worker y dos threads. La primera ejecución admite
la unidad test todavía basada en el current global y crea el enlace propio. Si el enlace test
ya existe, añadir `--expected-test-current ID_TEST_ANTERIOR`. Se ejecuta daemon-reload sólo al
cambiar/restaurar ese drop-in; no se edita ni reinicia ninguna unidad de producción.

Antes de la ventana crea un overlay `/opt/radar-community/deployments/<id>-test/frontend`
con `frontend/dist/` verificado y todos los assets anteriores de test. Colisiones con bytes
distintos abortan; no se altera el artefacto. Prepara estáticos test versionados, conserva
los hashes anteriores (también LICENSE sin extensión, fuentes y compresiones), valida cada
padre contra symlinks y ejecuta collectstatic con override sólo para ese proceso.

Sólo puede pausar/restaurar `radar-community-clean-test.timer` si estaba activo. Backup, health,
clean-production y los cron Cloudflare permanecen intactos. Comprueba que el backup compartido
esté inactivo y no programado dentro de la ventana prevista (900 segundos por defecto,
`--maintenance-window-seconds` para explicitarla). Si no puede demostrarlo, aborta; no pausa
el backup ni ignora borrados de sesiones. Mantener la ventana sin otros importadores o tareas
manuales Radar. Una tarea compartida que altere filas causa fallo del gate, no una excepción.

Detiene sólo la API test, respalda su entorno/drop-in y su base, verifica el dump con
`pg_restore --list`, captura **todas** las filas, migra adiciones y compara el contenido y
esquema originales. No excluye sesiones ni snapshots, no usa --fake y no publica con un gate
fallido. Sólo entonces actualiza el backend link propio, el frontend link test y exclusivamente
DJANGO_STATIC_ROOT de test.env conservando dueño/grupo/modo/xattrs. Legal y harvesting siguen
cerrados; no se importan datos por esta herramienta.

La salud comprueba loopback test con Host y X-Forwarded-Proto HTTPS: API, lectura de catálogo,
capacidades cerradas, proxy Nginx, HTML y assets/estáticos con hash. No demuestra el dominio
público, túnel ni Cloudflare: verificar y reportar esos recorridos por separado.

Si falla salud, revierte sólo enlaces/env/drop-in de test, hace daemon-reload cuando corresponda
y arranca el código test anterior; global/current y producción siguen intactos. Nunca restaura,
elimina o revierte una base. Si falla o queda indeterminado el gate tras migrar, deja la API
test detenida para inspección. Los timers originalmente inactivos permanecen así. Los fallos de
recuperación se informan, sin ocultar diferencias ni sobreescribir cambios de otro operador.

Evidencia, logs y respaldos privados: `/var/lib/radar-community/activations/<id>-test/`.
La salida no contiene DSN ni filas. No sobrescribe/reanuda intentos anteriores. SIGKILL,
pérdida de energía y cambios concurrentes requieren recuperación manual desde activation.json
y los respaldos. No existe una transacción conjunta de DB, enlaces y systemd.

## Activación aislada de producción autorizada

La petición posterior del propietario autoriza `--only-production`. Es mutuamente
excluyente con `--only-test`: selecciona únicamente la BD y unidad de producción,
conserva los enlaces aislados de TEST y no pausa sus timers. Exige el hash explícito
`--approved-plan-production`, backup, gate del clon y conservación real de filas.
La protección de respaldos compartidos se mantiene: si están activos o vencen durante
la ventana se aborta, sin detenerlos. Los perfiles privados de ambas instancias no se
copian entre bases. La evidencia del lote de cincuenta imágenes se registra aparte.
