# Estado operativo actual: 8 de diciembre de 2026

**Producción y TEST ejecutan `20261208-security-aed9448`**, código de main
`e54480c5fe82ae902e8977ea4ffda1321998507d` integrado mediante
[PR #76](https://github.com/Radar-Cultural/radar-community/pull/76). CI del PR y main
verdes. TEST se validó antes de activar producción. No hubo migraciones ni importaciones.

El mantenimiento actual usa Django 5.2.20 y herramientas frontend corregidas. Los 91
archivos compilados de la interfaz son idénticos a los de la release previa. Suite de
328 casos por entorno SQLite/PostgreSQL local y ARM/PostgreSQL17; CI correcto. Las
auditorías npm/Python y GitHub no mostraron avisos conocidos abiertos al verificar.
[Versiones, fuentes y límites](security-maintenance-2026-12.md).

La portada prioriza Puebla y permite cercanía temporal con gustos explícitos; el
carrusel admite arrastre, tacto y teclado, sin duplicados ni avance automático
([#67 y evidencia](home-discovery.md)). El mapa agrupa ajustes secundarios, mantiene
cantidad de 1–100 por página y radio contextual, y ofrece modos avanzado y compatible
([#70](map-beta.md)). Conserva las clases del motor al actualizar marcadores, calcula
el menor intervalo longitudinal y apila mapa/lista en tablet
([#72 y evidencia](map-viewport-fit.md)).

Producción conserva **50 eventos** y TEST **258**. El descubrimiento de portada tenía
23 funciones elegibles en producción y 115 en TEST; ambas priorizaban una de Puebla.
El mapa cargaba 21/36 eventos y representaba por puntos/grupos sus 19/21 registros con
coordenadas, sin marcadores recortados. Son conteos observados, no metas ni datos inventados.
Las imágenes mantienen su procedencia, derechos y atribuciones.

Cada instancia conserva base, usuarios, cookies, secretos y VAPID propios. **Registro,
contribuciones y Web Push permanecen habilitados**. Integraciones privadas, propuestas
nativas y recolección conservan sus flags cerrados. Sólo cambió STATIC_ROOT para usar
los estáticos de cada release; las demás variables permanecieron iguales.

Los enlaces backend son `/opt/radar-community/current` y
`/opt/radar-community/instances/test/current`. Los frontend se sirven desde
`/opt/radar-community/deployments/20261208-security-aed9448-{production,test}/frontend`.
Se conservaron assets y releases anteriores para páginas abiertas y rollback.

Respaldo local correcto, flags y conteos comprobados antes y después. La suite del mapa
pasó 328 pruebas SQLite y CI PostgreSQL17/Python3.12, más pruebas de geometría con Node.
La entrega de portada también pasó 328 casos PostgreSQL18.7 local y 30 focales PG17/ARM.
Ambos dominios pasaron seis tamaños/temas Chromium159, ambos modos, filtros, paginación,
radio de 500 km y widget oscuro. Brave158 temporal comprobó WebGL/2D en ambos dominios.
API no-store/DYNAMIC, assets200, OG de portada y mapa PNG200 y TEST noindex verificados.
No se afirma una prueba de carga masiva ni una nueva recepción push en esta entrega.

Artefacto: `b6ef23642f3df660f3c4dfc9be472b810ed21c1bae8c2b1eb9dc8df151b8b79f`.
Manifiesto: `27edd1861c115016fb5582b3a64d250fe3b0618595cdfa4e1366a4454ab806f5`.
[Evidencia HTTPS](evidence/2026-12-08-security/public/https.json).

No se modificaron Nginx, Cloudflare, unidades systemd ni otros despliegues. Sólo se
reiniciaron los servicios específicos de Radar por instancia. R2 sigue aplazado y el
cron Cloudflare de operaciones continúa pausado. El historial de idiomas, recordatorios
y catálogo está en [la entrega anterior](notifications-languages-release.md).

---

La sección siguiente documenta el despliegue inicial; sus conteos, pruebas y versión
pertenecen a ese momento y no sustituyen el estado actual descrito arriba.

# Radar Cultural: despliegue observado el 29 de noviembre de 2026

## Estado y versión

Ambos dominios están publicados por HTTPS desde la Raspberry `sshs-pi5.wacoding.org`.
Se desplegó una copia fija autorizada por el propietario, con manifiesto SHA-256 de cada
archivo, fuera de los checkouts de desarrollo. No se crearon commits ni se actualizaron,
limpiaron o sobrescribieron los repositorios existentes del servidor.

Release: `/opt/radar-community/releases/20261129-verified-8006f58`.
`/opt/radar-community/current` apunta a ese directorio. `8006f58` identifica el commit base;
el código incluye los cambios backend verificados sin commit, descritos en el manifiesto,
y no debe confundirse con el contenido de un commit publicado.

El backend corresponde a la copia que pasó la suite de 152 pruebas. Se excluyeron las
modificaciones concurrentes posteriores a `openapi.yaml` y `nearby_views.py`. El frontend
procede del último build ya completado y se conserva separado del rediseño en curso.
Los dos dominios usan los mismos archivos de aplicación y frontend; tienen bases, usuarios,
secretos, cookies y directorios de estáticos independientes.

La compatibilidad `/api/v1/` → `/backend/api/v1/` permite que ese build siga consumiendo la
API. El contrato y las URL generadas por Django usan `/backend`. El próximo build del agente
frontend deberá consumir directamente `/backend/api/v1`; no se modificó su código para este despliegue.

## Rutas y servicios

| Elemento | Producción | Pruebas |
| --- | --- | --- |
| Sitio | https://radarcultural.mx/ | https://test.radarcultural.mx/ |
| Portal de datos | https://radarcultural.mx/backend/ | https://test.radarcultural.mx/backend/ |
| Esquema de eventos | https://radarcultural.mx/backend/esquema/ | https://test.radarcultural.mx/backend/esquema/ |
| API | https://radarcultural.mx/backend/api/v1/ | https://test.radarcultural.mx/backend/api/v1/ |
| Administración | https://radarcultural.mx/backend/admin/ | https://test.radarcultural.mx/backend/admin/ |
| Nginx, loopback | 8093 | 8095 |
| Gunicorn, loopback | 8210 | 8211 |
| Servicio systemd | `radar-community-production` | `radar-community-test` |
| Base PostgreSQL | `radar_community_prod` | `radar_community_test` |

El entorno de pruebas entrega `noindex, nofollow` y un robots que excluye todo el sitio.
El catálogo empieza vacío en ambas bases: no se copiaron los eventos DEMO de SQLite.
Cada instancia tiene un administrador privado independiente; los accesos no viven en Git.

## PostgreSQL y recursos

Se creó exclusivamente para Radar el clúster `17/radar`, puerto **55433**, escuchando sólo
en `127.0.0.1`. El clúster `17/main` y sus bases de otras aplicaciones permanecen intactos.
Se habilitaron checksums de páginas, autenticación SCRAM, 64 conexiones y 256 MB de
`shared_buffers`. Cada rol de aplicación tiene límite de 24 conexiones, acceso sólo a su
propia base y no puede crear bases, roles ni operar como superusuario. Se aplicaron límites
de sentencias, espera de bloqueos e inactividad en transacciones a cada rol/base de Radar.

Gunicorn usa 2 procesos × 2 hilos en producción y 1 × 2 en pruebas, con reciclado de
procesos, tiempos de espera y reinicio ante fallos. Las unidades tienen límites de CPU,
memoria y tareas, usuario del sistema propio y escritura restringida a su estado.
El clúster Radar también tiene límites propios de recursos; no se cambió la configuración
global de PostgreSQL. Una caída del clúster no debe detener definitivamente las aplicaciones:
la dependencia de arranque es `Wants`, y el clúster tiene reinicio ante fallo.

Nginx limita peticiones y conexiones por cliente, y aplica una cuota más estricta a login
y escrituras. El tamaño máximo de cuerpo es 2 MB. No existe en esta entrega un endpoint de
importación masiva ni una cola de trabajos: para cargas grandes se deben usar lotes acotados,
respetar 429 y los tiempos de espera, y conservar revisión editorial.

## Cloudflare

Se reutilizó el túnel dedicado `RC Tunnel`, ya sano y con los DNS correctos. No fue necesario
reiniciar Cloudflared ni modificar el túnel compartido de otras aplicaciones.

Mediante el plugin Cloudflare se crearon reglas limitadas a `radarcultural.mx` y
`test.radarcultural.mx`:

- Estáticos de `/assets/` y `/backend/backend-static/` elegibles para caché respetando el origen.
- API, administración, fichas de eventos y sitemaps excluidos de caché en el borde.
- Bloqueo de sondeos de archivos secretos y métodos HTTP no utilizados en esos dos hosts.

Sólo `/embed/` y el preview Django público permiten iframe; los paneles administrativos
conservan `X-Frame-Options: DENY`. Ambas excepciones son de lectura pública, sin formularios privados.

Los estáticos produjeron `CF-Cache-Status: HIT`; la API devolvió JSON con `Cache-Control:
no-store` y sin HIT. Se conservaron las protecciones administradas existentes. No se
activaron productos de pago, cambios de plan, Workers, R2 o infraestructura ajena.
El plan Free sólo permite expresiones por ruta en rate limiting; no se añadió una regla de
tasa para toda la zona que pudiera afectar otros hostnames. Los límites por host se aplican
en Nginx. Los clientes API deben enviar un User-Agent identificable: el identificador
genérico de urllib fue rechazado por Cloudflare, mientras que el de la comprobación Radar
y el navegador real funcionaron.

## Secretos y accesos

Los archivos `/etc/radar-community/production.env` y `test.env` tienen permisos 0640 y grupos
distintos para cada servicio. `/etc/radar-community/access.private.json` tiene permisos 0600.
Una copia privada de accesos se entregó en el equipo del propietario en
`~/.local/share/radar-cultural/raspberry-20261129/`. No adjuntar su contenido a issues o commits.

Para administrar PostgreSQL desde una computadora usar SSH, sin abrir el puerto público:

```bash
ssh -N -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:15433:127.0.0.1:55433 \
  -i ~/.ssh/wac_portal_codex_ed25519 wac@sshs-pi5.wacoding.org
```

En el cliente PostgreSQL local usar host `127.0.0.1`, puerto `15433`, y los datos de la
instancia indicados en el archivo privado. No configurar como host remoto la dirección
pública de la Raspberry para una conexión directa al puerto de la base.

## Respaldos, limpieza y salud

- `radar-community-backup.timer`: diario a las 03:30, hora del servidor en México, con
  retraso aleatorio de hasta cinco minutos. Conserva las últimas catorce ejecuciones
  completas en `/var/backups/radar-community/`, con permisos privados. Antes del dump limpia
  las sesiones expiradas de ambas instancias.
- Incluye dumps de ambas bases, roles del clúster exclusivo y configuración/código exacto
  para reconstruir el release. Los respaldos contienen secretos y deben custodiarse como tales.
- Se restauraron los dos dumps iniciales en bases temporales: cada una conservó 38
  migraciones, un administrador y cero eventos. Las bases temporales se eliminaron.
- Se guardó una copia inicial privada fuera de la Raspberry, en el equipo del propietario.
  La copia externa periódica todavía requiere elegir un destino y su política; no está
  automatizada ni equivale a alta disponibilidad.
- `radar-community-clean-production.timer` y `radar-community-clean-test.timer`: limpieza
  de snapshots expirados cada quince minutos.
- `radar-community-health.timer`: cada dos minutos revisa servicios, lectura real de ambas
  bases mediante la API y un respaldo completo de menos de 36 horas. Registra fallos en
  journal; no envía alertas a un contacto externo todavía no definido.
- Los logs de Radar aprovechan la rotación de catorce días ya existente de Nginx.

Comprobaciones de operación:

```bash
sudo systemctl status radar-community-production radar-community-test postgresql@17-radar
sudo systemctl list-timers 'radar-community-*'
sudo journalctl -u radar-community-health.service -n 20
sudo journalctl -u radar-community-production.service -n 50
sudo systemctl start radar-community-backup.service
```

## Evidencia y límites de capacidad

Las comprobaciones públicas verificaron 32 observaciones por HTTPS, incluidos login de ambos
administradores, cookies Secure y host-only, rechazo de escritura sin CSRF, replay de cookies
entre instancias rechazado, JSON, estáticos, sitemaps y 404 de una ficha inexistente.
Se revisaron ambos esquemas en navegador real y la agenda vacía sin errores JavaScript.
La conexión real a Wikidata desde la Raspberry devolvió cinco candidatos para una consulta
de prueba; no creó correspondencias ni publicó identidades automáticamente. Se verificaron
las redirecciones HTTP a HTTPS y el rechazo de sondeos de archivos secretos en ambos hosts.

Una base PostgreSQL temporal, sin ruta pública, recibió 10 000 fixtures de prueba. Se
ejecutaron 60 solicitudes a las vistas de listado, descubrimiento y proximidad con cuatro
hilos: cero errores, mediana 575 ms y p95 844,4 ms, limitando la prueba a una CPU.
La inserción de fixtures tomó 3,59 s; las consultas, 9,31 s en total. Se eliminaron la base,
el rol y sus archivos privados al terminar. Es una medición de vistas Django en proceso,
no una prueba completa de carga de Internet ni una garantía de capacidad ilimitada.

Una Raspberry con almacenamiento en microSD sigue siendo un único origen. La caché del
borde reduce la carga de estáticos; no aumenta por sí sola la capacidad de escritura de
PostgreSQL. Para crecimiento sostenido se deberá medir tráfico real, latencia de consultas,
espacio y almacenamiento, y dimensionar el siguiente paso con esos datos.

## Reversión y próximas actualizaciones

El frontend anterior y el sitio Nginx previo están conservados. El respaldo anterior al cambio
está en `/var/backups/radar-community/predeploy-20261129/`. No restaurar una base encima de
otra sin un respaldo nuevo y una decisión explícita: revertir código no revierte migraciones.

Para una siguiente versión preparar otro directorio inmutable, validar su manifiesto y
dependencias, respaldar, revisar migraciones, comprobar en privado y cambiar los enlaces
atómicamente. Los cambios de las dos instancias deben referirse al mismo release. Mantener
los `.env`, secretos, estado y bases fuera del release. No ejecutar nuevamente scripts de
provisión inicial sobre una instalación existente.

## Registro y términos

El propietario proporcionó los datos públicos del responsable mediante configuración privada.
Registro y perfil difusor están habilitados en TEST con documentos versionados y CSRF;
producción conserva su configuración anterior con esos canales cerrados. La propuesta
completa está en [terminos-propuesta.md](terminos-propuesta.md); no se presenta como un
contrato definitivo ni sustituye el aviso integral. Publicar datos reales y revisar esos
documentos precede a habilitar estas funciones. El panel administrativo privado sí funciona.

Fuentes técnicas contrastadas: [Django 5.2, despliegue](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/),
[PostgreSQL 17, conexiones](https://www.postgresql.org/docs/17/runtime-config-connection.html),
[Cloudflare, cabeceras de origen](https://developers.cloudflare.com/fundamentals/reference/http-headers/),
[reglas de caché](https://developers.cloudflare.com/cache/how-to/cache-rules/settings/) y
[disponibilidad de rate limiting](https://developers.cloudflare.com/waf/rate-limiting-rules/#availability).


La actualización de mapa, cuenta de Luna, imágenes, SEO y los PR posteriores se registra
en [la entrega TEST](test-map-accounts-2026-11-29.md). El timer nuevo de Luna sólo recopila
para revisión; detenerlo antes de futuras capturas de conservación y reactivarlo después.
El cron Cloudflare de operaciones permanece pausado y no se activó R2.
