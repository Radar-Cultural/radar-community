# Despliegue

## Estado real

Producción y TEST sirven la release del 8 de diciembre de 2026. El estado autoritativo de
servicios, bases, flags y verificación está en [production-runtime.md](production-runtime.md).
Registro y contribuciones están habilitados con aviso vigente; el valor seguro por defecto
continúa cerrado cuando faltan datos legales. Las secciones siguientes conservan instrucciones
de preparación y referencias del despliegue inicial, no sustituyen el inventario actual.

```text
Cloudflare Tunnel dedicado → Nginx 127.0.0.1:8093 / :8095
  → frontend: release fijo compartido
  → /backend/: Gunicorn 127.0.0.1:8210 / :8211 → PostgreSQL 17/radar :55433
```

Los checkouts existentes del servidor se conservaron. Esta entrega usó una copia fija
autorizada con manifiesto, para excluir el trabajo frontend concurrente. Para las siguientes
actualizaciones Git se mantiene el procedimiento de árbol limpio y avance fast-forward.

## Referencia del despliegue anterior

Antes de esta publicación se servía únicamente el frontend:

```text
Cloudflare Tunnel dedicado → Nginx 127.0.0.1:8093 → /var/www/radarcultural.mx/current
```

`current` es un enlace simbólico a un directorio inmutable. Cambiar el enlace hace atómica la
publicación del frontend. El directorio anterior permanece disponible para reversión; los
servicios backend actuales se detallan en el inventario enlazado arriba.

Con `DEBUG=False`, la aplicación exige una `DATABASE_URL` PostgreSQL y rechaza `DJANGO_ALLOWED_HOSTS=*` antes de iniciar.
HSTS empieza con una hora y sin `includeSubDomains` ni `preload`. Aumenta su duración sólo después de comprobar HTTPS en el dominio público; habilita las otras opciones únicamente si todos los subdominios están bajo el mismo compromiso HTTPS y se decidió registrarlo para precarga.
`check --deploy` avisará con `security.W005` y `security.W021` mientras esas opciones permanezcan desactivadas; documenta esa decisión en la revisión del despliegue. La CI ejecuta `python -m radar_api.deployment_checks`, que admite sólo esos dos avisos y falla ante cualquier otro aviso o error. Un aviso sobre la fortaleza de `DJANGO_SECRET_KEY` sí requiere corregir el secreto real antes de publicar.

El build contiene `index.html` por ruta para `/agenda/`, `/mapa/`, `/cuenta/`, `/publicar/`,
`/widgets/`, `/embed/`, `/privacidad/`, `/terminos/` y `/codigo-de-conducta/`. Nginx debe reconocer
los directorios con `index index.html` y `try_files $uri $uri/ /index.html`; verifica con `curl` que
las dos páginas legales devuelvan `noindex` en el HTML inicial. El sitemap estático del build
incluye sólo portada, agenda y código de conducta mientras la API no esté desplegada.

El registro público y las contribuciones deben seguir con `PUBLIC_ACCOUNTS_ENABLED=False` y
`COMMUNITY_CONTRIBUTIONS_ENABLED=False` hasta publicar aviso integral, términos definitivos y
responsable verificable. Antes de publicar el mapa, contrata o aprueba un proveedor de teselas,
configura `VITE_MAP_TILE_URL`, conserva atribución OpenStreetMap y revisa su cuota y política de
privacidad. Los widgets iframe necesitan una política `frame-ancestors` que permita los orígenes
que decida la coordinación; comprueba la respuesta real de `/embed/` con el host de prueba.

## Actualizar el checkout

En el servidor, dentro del checkout de Radar Community:

```bash
git status --short
git fetch origin main
git merge --ff-only origin/main
```

El árbol debe estar limpio antes de actualizar. Si `git status` muestra cambios, detén el despliegue e identifica su propietario. No uses `git reset --hard`, `git clean -fd` ni sobrescribas trabajo del servidor.

`git merge --ff-only origin/main` y `git pull --ff-only origin main` son equivalentes para este flujo; se prefiere separar `fetch` y `merge` para poder inspeccionar el commit antes de aplicarlo.

## Publicar el frontend

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm format:check
pnpm lint
pnpm typecheck
pnpm build
cd ..

release_sha="$(git rev-parse --short=12 HEAD)"
release_dir="/var/www/radarcultural.mx/releases/$release_sha"
sudo install -d -o wac -g www-data -m 0750 "$release_dir"
sudo rsync -a --delete frontend/dist/ "$release_dir/"
sudo ln -sfn "$release_dir" /var/www/radarcultural.mx/current
```

Después verifica el origen y el dominio público. Una actualización de archivos no requiere reiniciar Nginx ni Cloudflared:

```bash
curl -fsSI -H 'Host: radarcultural.mx' http://127.0.0.1:8093/
curl -fsSI https://radarcultural.mx/
curl -fsS https://radarcultural.mx/robots.txt
curl -fsS https://radarcultural.mx/sitemap.xml
curl -fsS https://radarcultural.mx/privacidad/
curl -fsS https://radarcultural.mx/terminos/
```

Conserva al menos el release anterior. Para rollback del frontend, cambia `current` al release verificado anterior y repite las comprobaciones.

## Preparar el backend por primera vez

No ejecutes esta sección hasta contar con autorización, PostgreSQL, respaldo, variables y unidad systemd específica.

1. Crear `backend/.venv` con el Python de producción.
2. Instalar `backend/requirements.txt` dentro de esa venv.
3. Crear base y usuario PostgreSQL con privilegios sólo sobre su propia base.
4. Guardar variables en un archivo root-only fuera del repositorio.
5. Ejecutar `check --deploy`, migraciones y `collectstatic`.
6. Crear `radar-community-api.service` con Gunicorn y un socket dedicado.
7. Añadir en el sitio Nginx únicamente `/api/`, `/admin/`, `/backend-static/`, `/eventos/`, `/sitemap.xml` y `/sitemap-*.xml` hacia ese socket. La ruta `/eventos/` debe ir a Django antes del fallback de Vue para conservar HTML indexable y `404` reales para eventos no públicos. Las rutas del sitemap dinámico deben ir a Django; sin backend, el build de Vue sirve un mapa estático sólo de páginas públicas. El mismo origen para Vue y Django evita CORS abierto y permite cookies de sesión con CSRF.
   En las ubicaciones hacia Gunicorn, establecer `Host` desde el host validado por Nginx y sobrescribir `X-Forwarded-Proto` con el esquema HTTPS autenticado por el borde; no transmitir ninguno de esos encabezados desde el cliente sin validación. Django no usa `X-Forwarded-Host`. Comprobar las URL canónicas y los redirects tras publicar por Cloudflare Tunnel.
8. Mantener el mismo túnel: Cloudflare sigue apuntando a Nginx `8093`.
9. Verificar `GET /api/v1/status/`, un catálogo vacío, que `POST /api/v1/events/` responda `405`, y que `/eventos/<slug>/` entregue HTML con Schema.org sólo para un evento aprobado. Un slug ausente o retirado debe responder `404` desde Nginx y el dominio público. Verificar también que `/sitemap.xml` y `/sitemap-events.xml` salgan de Django y que un evento retirado desaparezca del mapa.

## Actualizar frontend y backend

Cuando el backend esté operativo:

```bash
git fetch origin main
git merge --ff-only origin/main

backend/.venv/bin/python -m pip install --requirement backend/requirements.txt
backend/.venv/bin/python backend/manage.py check
backend/.venv/bin/python backend/manage.py migrate --noinput
backend/.venv/bin/python backend/manage.py collectstatic --noinput
sudo systemctl restart radar-community-api.service
sudo systemctl is-active radar-community-api.service
curl -fsS https://radarcultural.mx/api/v1/status/
```

Publica el frontend con un nuevo directorio de release después de que la API requerida esté sana. No reinicies servicios ajenos ni la instancia general de Cloudflared.

## Rollback del backend

Un rollback de código no revierte automáticamente el esquema. Antes de una migración de producción, confirma respaldo y reversibilidad. Si el cambio es incompatible, aplica el procedimiento documentado para esa migración; no uses `migrate --fake` como atajo.


## Backend de esta actualización

La configuración de dos instancias bajo `/backend` está en [backend-domains.md](backend-domains.md).
El portal público y el diagrama se sirven con Django Templates. Cada instancia requiere
PostgreSQL, secretos y cookies propios. Programar `purge_discovery_snapshots` cada 15 minutos.
Sólo el endpoint Django de vista previa del widget permite iframe; las demás vistas
conservan protección contra inclusión en marcos. El cambio de hostname en el cliente
apunta a `/backend/api/v1` para ambos dominios y conserva el proxy Vite local.
Estos archivos no crean túneles ni modifican servicios del servidor.
