# Operación externa exclusiva de Radar

Contrato privado de infraestructura, separado de la API cultural Django. R2 requiere alta
manual de facturación; el destinatario está confirmado. Disponibilidad y heartbeat pueden
activarse por separado con un namespace KV exclusivo. No activar copias externas ni afirmar
recuperación hasta probar subida, descarga, descifrado y restauración.

- Bucket R2 Standard privado, exclusivo de Radar, sin r2.dev ni dominio público. Retención
  de 31 días para `backups/`. No se reutilizan buckets ni claves de otras aplicaciones.
- Worker exclusivo, con binding al bucket y correo limitado al destinatario confirmado.
- `PUT /backups/YYYY-MM-DD/{manual|scheduled}`: token de carga; cuerpo cifrado AES-256-GCM,
  SHA-256 y tamaño máximo 80 MiB. Sólo fecha UTC actual. Dos nombres inmutables por día;
  un reintento devuelve la identidad del respaldo ya existente y nunca lo sobrescribe.
- `POST /heartbeat`: token de carga, JSON <=4096 bytes con `ok` booleano. El Worker fija
  la hora de recepción; el emisor no puede adelantar el reloj del monitor.
- `GET /restore/backups/YYYY-MM-DD/{manual|scheduled}.rcb`: token de recuperación distinto,
  conservado fuera de la Raspberry. Devuelve sólo el archivo cifrado solicitado.
- `GET /status`: token de recuperación; estado técnico reducido, sin secretos ni datos de eventos.
- `POST /check`: token de recuperación; ejecuta las mismas comprobaciones del cron para
  diagnóstico, como máximo una vez por minuto. Sólo consulta los dos dominios fijos de Radar.
- `POST /notification-test`: token de recuperación; mensaje fijo al destinatario autorizado,
  como máximo una prueba por hora. No acepta destinatarios ni texto del cliente.
- Resto: 404; método no admitido: 405; falta de autenticación: 401; tamaño inválido: 413.
- Cron cada cinco minutos: lee ambas API públicas, heartbeat (<10 minutos) y último respaldo
  externo (<36 horas). Confirma dos fallos consecutivos antes de alertar, informa recuperación
  y limita recordatorios a uno cada seis horas. No depende de que la Raspberry esté encendida.
- Mientras `BACKUP_ENABLED=false`, las rutas de respaldo y recuperación devuelven 503 y el
  estado declara `backup_status=pending_activation`; no se simula una copia disponible.
- Heartbeat cada tres minutos y monitor cada cinco: unas 768 escrituras KV por día, más las
  pruebas puntuales. La cuota Free es compartida por cuenta y sus límites pueden interrumpir
  comprobaciones. KV clásico tiene propagación eventual; el umbral de diez minutos la tolera.
- La llave AES se guarda con permisos 0600 en la Raspberry y en una copia privada del
  propietario. Cloudflare recibe sólo archivos cifrados. Nunca se guarda en Git.

Límite teórico de objetos: dos × 80 MiB × aproximadamente 32 días (<6 GiB). La cuota gratuita
de R2 es compartida por cuenta; no es un presupuesto ni una garantía de factura cero. Se
mantienen el límite por archivo y la retención aun cuando crezca la base.

Las comprobaciones locales con dobles no acreditan un despliegue ni una entrega de correo.
Los eventos importados siguen un proceso editorial aparte y no alteran este protocolo.
