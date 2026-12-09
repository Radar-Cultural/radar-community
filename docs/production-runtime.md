# Estado operativo actual: 8 de diciembre de 2026

**Producción y TEST ejecutan `20261208-native-i18n-f22a480`**, integrado como main
`c652bce5ce53de6ee0bc4a8c7d5ff41d165f1313` mediante
[PR96](https://github.com/Radar-Cultural/radar-community/pull/96).
CI del [PR48231504111](https://github.com/Radar-Cultural/radar-community/actions/runs/48231504111)
y de [main48231753285](https://github.com/Radar-Cultural/radar-community/actions/runs/48231753285)
verdes: workflow correcto, SHA y ambos jobs. Backend/frontend del artefacto coinciden con
main. ARM/Python 3.13/PostgreSQL 17: **416 pruebas en 96,443 s**, dos omisiones, base aislada;
rol de validación ya sin CREATEDB.

## Producto, organizaciones y controles

Portada, Colaborar y README presentan una plataforma cultural vigente, con historia del
concurso conservada aparte. Navegación previa y créditos preservados; aviso de licencia
muestra la CC BY 4.0 existente. [Alcance, pruebas y límites](startup-presentation.md).
Formularios de aportaciones y sus confirmaciones en ES/EN/FR/PT: [alcance y evidencia](native-language-coverage.md). La cobertura de todas las rutas y errores continúa en #92; el canal nativo sigue cerrado.

[Mi cuenta](https://radarcultural.mx/cuenta/#solicitudes-organizacion) permite a personas
difusoras pedir alta o acceso inicial a una organización. Solicitud privada, revisión humana,
sin autorrevisión ni acceso automático. Equipos con historial utilizan invitaciones.
Django Admin conserva publicación de eventos. [Contrato y límites](organization-requests.md).

Registro, contribuciones, solicitudes y Web Push habilitados. Integraciones, propuestas
nativas y harvesting cerrados. Correo real y seguridad por correo apagados: #80 depende de
activación y recepción real de Resend. Invitaciones manuales disponibles. No se instaló
un worker de envío por haber pasado pruebas con un doble local.

## Datos y migraciones

Esta entrega no ejecutó migraciones ni importaciones. Mantiene **258 eventos TEST y 50 en
producción**. La migración aditiva anterior `accounts0010` y su comparación de 59 tablas
con 1.780 filas TEST / 766 de producción intactas se documentan en
[evidencia de solicitudes](evidence/2026-12-08-organization-requests/operations.json).
No hubo bajas, modificaciones o entidades ficticias para poblar el catálogo en esta entrega.
TEST conserva Luna como único perfil verificado; producción mantiene su estado vacío real.

## Configuración, respaldo y operación

Respaldo fresco antes de cada activación. TEST se activó y auditó antes de producción, con
el mismo artefacto y bases/usuarios separados. Sólo se sustituyó STATIC_ROOT. Nueve flags,
versión del aviso `2026-12-08-organizations`, claves, cookies y demás líneas del entorno
se conservaron. El operador rechaza cualquier migración pendiente y revierte código/entorno
si sus comprobaciones fallan.

Los timers `radar-community-organization-requests-{test,production}` siguen enabled/active,
horarios con límite 1000. Se conservan las unidades instaladas en PR89. Sólo se operaron
servicios y archivos de Radar; Nginx, Cloudflare y otros despliegues permanecieron intactos.
R2 aplazado y cron de operaciones Cloudflare conserva su pausa.

Backend: `/opt/radar-community/current` y `/opt/radar-community/instances/test/current`.
Frontend: `/opt/radar-community/deployments/20261208-native-i18n-f22a480-{production,test}/frontend`.
Rollback de código conservado: `20261208-startup-f72bde6`. No implica restaurar bases
ni eliminar tablas.

Artefacto363 archivos SHA256:
`a007b8c6048a1be4c1f999e79e6022245ef766337c263d0cf8a1f7b7909f7eb8`.
Manifiesto: `8ee3cae12dba367147c554947f1bd8bc0aab2b075f88686c1e58f17ee5916300`.
[Evidencia](evidence/2026-12-08-native-contributions/): local, ARM, activaciones y dominios
públicos separados.

## Verificación y límites

416 pruebas SQLite 76,584 s / 16 omisiones; frontend instalación fijada, formato/lint/tipos,
nueve pruebas Node y build. 24 casos formulario, cuatro flujos reales aislados, errores/copia
y recuperación; 24 modales y 24 casos compilados con canal apagado. Dos 429 públicos controlados
en repetición rápida registrados explícitamente, sin reducir límites. Capturas y reportes
separados. Servidores propios 8022/5194/5196 cerrados.

Cada dominio pasa nueve revisiones públicas de etiquetas/alternativas/canal cerrado: seis
tamaños/temas ES y móvil EN/FR/PT. Sin desbordes, errores JS/HTTP inesperados, escrituras o
consultas al canal público deshabilitado. Catálogo 200 / 258 TEST / 50 producción y cabeceras
Cloudflare/DYNAMIC; TEST conserva noindex. Capturas estabilizadas e inspeccionadas; no se
reproduce GitHub en público ni se demuestra por ello su disponibilidad. Las mutaciones
privadas se verificaron sólo en la base aislada; no se crearon personas o aportaciones
ficticias en vivo. Correo, push, aprobaciones humanas, carga masiva y restauración requieren
sus propias evidencias. La checklist general sigue activa.

---

El historial siguiente describe el despliegue inicial y sus cifras de aquel momento;
no sustituye los controles y versión vigentes descritos arriba.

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
