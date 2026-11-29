# Django bajo /backend en los dos dominios

Ambas instancias se desplegaron y comprobaron por HTTPS el 29 de noviembre de 2026.
Consulta [production-runtime.md](production-runtime.md) para los puertos, archivos y servicios
reales. Este documento conserva las instrucciones de configuración por instancia.

El frontend se publica en `https://radarcultural.mx/` y `https://test.radarcultural.mx/`.
El cliente selecciona `/backend/api/v1` en esos dos hostnames; localhost y Tailscale
conservan `/api/v1` mediante el proxy Vite actual. Las llamadas son del mismo origen:
el navegador consulta el dominio, y el proxy del servidor se comunica con Gunicorn local.
El navegador del visitante no puede usar `localhost` del servidor directamente.

`BACKEND_PATH_PREFIX=/backend` monta las rutas Django completas bajo ese prefijo.
El proxy debe **conservar el path**. No combinar esta configuración con un rewrite que
elimine `/backend`, ni con `FORCE_SCRIPT_NAME`. En local dejar el prefijo vacío.
Las URLs generadas por Django, estáticos, Admin y OpenAPI conservan el prefijo.

| Función | Producción | Pruebas |
| --- | --- | --- |
| Portal API | https://radarcultural.mx/backend/ | https://test.radarcultural.mx/backend/ |
| Esquema | https://radarcultural.mx/backend/esquema/ | https://test.radarcultural.mx/backend/esquema/ |
| Generador de widgets | https://radarcultural.mx/backend/widgets/ | https://test.radarcultural.mx/backend/widgets/ |
| API JSON/navegable | https://radarcultural.mx/backend/api/v1/ | https://test.radarcultural.mx/backend/api/v1/ |
| Admin | https://radarcultural.mx/backend/admin/ | https://test.radarcultural.mx/backend/admin/ |
| OpenAPI | https://radarcultural.mx/backend/openapi.yaml | https://test.radarcultural.mx/backend/openapi.yaml |

Estas rutas están disponibles en el despliegue verificado, con los límites de operación
descritos en el inventario. Localmente: `http://localhost:8000/esquema/`
con el prefijo vacío, o `/backend/esquema/` al usar el prefijo.

## Variables

Usar `backend/.env.production.example` y `backend/.env.test.example` como plantillas
de archivos privados `.env.production` y `.env.test` seleccionados mediante `DJANGO_ENV_FILE`.
Sin esa variable se conserva el `.env` local. Una ruta explícita inexistente falla al arrancar.
Las variables exportadas del proceso tienen prioridad sobre el archivo seleccionado. Cada una requiere
su propio SECRET_KEY, PostgreSQL, usuario/contraseña de base, nombre de cookie,
`DJANGO_STATIC_ROOT` y puerto. También se pueden usar dos directorios de instancia separados.
Producción usa 127.0.0.1:8000; pruebas, 127.0.0.1:8001. Los puertos son instrucciones
para Gunicorn, no variables que `runserver` consuma automáticamente.

`DEBUG=False`, hosts explícitos, CSRF confiando sólo en el dominio de la instancia y
cookies host-only mantienen separados ambos entornos. No configurar COOKIE_DOMAIN
en `.radarcultural.mx`. El registro y las contribuciones permanecen desactivados en
las plantillas públicas hasta completar la información legal requerida por #12.
No se habilita CORS global ni se comparten cuentas con Luna.

## Pasos manuales de operación

1. Provisionar PostgreSQL y copias de seguridad independientes; generar las claves.
2. Preparar cada directorio de instancia y su `.env` privado. Instalar las dependencias
   fijadas del backend, ejecutar `manage.py migrate`, `collectstatic --noinput` y
   `python -m radar_api.deployment_checks` con las variables reales de la instancia.
3. Iniciar Gunicorn ligado sólo a loopback, con el puerto de la instancia. No publicar
   `runserver` como servidor de producción.
4. Configurar Cloudflare y el proxy local: `/backend/*` → Gunicorn local de esa instancia,
   conservando path, `Host` y protocolo original; el resto → build del frontend.
   Sobrescribir `X-Forwarded-Proto` y los headers de cliente en el proxy de confianza.
   No aceptar esos headers desde conexiones arbitrarias a Gunicorn.
5. Configurar `API_NUM_PROXIES` según los saltos reales y límites de tasa del proxy.
6. Programar `manage.py purge_discovery_snapshots` cada 15 minutos en cada instancia.
7. Comprobar HTTPS, Admin con CSRF, estáticos, JSON, paginación, login y registro
   permitido/desactivado en **cada dominio**, y que una cookie de pruebas no autentique
   en producción. Evitar caché del contenido API retirado y de endpoints privados.

Los cambios aplicados a Nginx, systemd y Cloudflare constan en el inventario de despliegue.
El esquema es público pero sólo
expone una lista permitida de metadatos; nunca consulta filas de usuarios ni secretos.

## Vistas Django y diseño

El portal y el esquema usan Django Templates y estáticos del backend. El renderer
navegable de DRF mantiene JSON como formato por defecto; `Accept: text/html` abre la
interfaz y `Accept: application/json` o `?format=json` conserva el contrato.

El esquema tiene inspector accesible por teclado, leyenda, lista de modelos y simulación
ilustrativa de carga, consulta y conciliación. Los puntos se desplazan por los enlaces;
se puede detener el recorrido o desactivar el movimiento. `prefers-reduced-motion`
selecciona la representación estática. Cambiar pestaña cancela la animación.

La dirección visual aplica ui-experiencial y una consulta de ui-ux-pro-max: retícula,
tipografía local Poppins/Instrument, superficies claras y oscuras y colores por flujo.
Se consultaron cuatro candidatos de Awwwards (Gonski Data Lab, Clinia, Online Collection
y Tickerspark), con metadatos limitados; no se afirma haber validado sus interacciones.
La vista adapta los componentes HTML del proyecto sin incorporar bibliotecas de UI.
La comprobación final con Playwright y Chromium aislado cubre 1440×900, 768×1024 y
390×844: diagrama sin desbordamiento de página, partículas, detención, recorrido estático,
movimiento reducido, temas, inspector por teclado, widget y navegación HTML de la API.
El plugin Browser no estaba disponible en esa revisión; se utilizó Playwright en un
entorno temporal fuera del repositorio. El diagrama permite desplazamiento horizontal
intencional y tiene una lista alternativa. Login/logout local se verificó antes con
una cuenta temporal eliminada; el bloqueo reportado al escribir usuario no se reprodujo.
La comprobación pública de los dominios queda para después de la configuración manual.


## Arranque manual con el mismo código

Ejemplo de comandos por instancia; antes completar los archivos privados con valores reales:

```bash
DJANGO_ENV_FILE=.env.production .venv/bin/python manage.py migrate --noinput
DJANGO_ENV_FILE=.env.production .venv/bin/python manage.py collectstatic --noinput
DJANGO_ENV_FILE=.env.production .venv/bin/python -m radar_api.deployment_checks
DJANGO_ENV_FILE=.env.production .venv/bin/gunicorn radar_api.wsgi:application --bind 127.0.0.1:8000
```

En otro proceso, usar `.env.test` y `--bind 127.0.0.1:8001`, ejecutando también migraciones,
estáticos y comprobaciones con su archivo propio. Las rutas relativas de `DJANGO_ENV_FILE`
y `DJANGO_STATIC_ROOT` se resuelven desde `backend/`. Ambos secretos deben ser diferentes;
no copiar una SQLite DEMO a una instancia pública.

## Evidencia local adicional

Se verificaron dos procesos Gunicorn con `DEBUG=False`, PostgreSQL18.7, bases, claves,
cookies y estáticos independientes. Se comprobaron `/backend`, manifest, login, CSRF,
registro deshabilitado, reproducción de cookies rechazada entre instancias y contenido
independiente. La colección pública ejecutó 19 consultas y 35 aserciones sin fallos sobre
Gunicorn. El HTTPS se simuló mediante los encabezados del proxy en loopback; esto no prueba
DNS, TLS ni túneles públicos por sí sola. La comprobación pública posterior y la configuración
real están en `production-runtime.md`. Wikidata respondió una búsqueda real de hasta cinco candidatos;
los resultados siguieron sin verificar y no se crearon correspondencias automáticamente.
