# Estado personal y Web Push (#56)

Radar es la autoridad del favorito y recordatorio privado. Sólo sesión propia con CSRF;
ningún cliente externo ni Luna recibe identidad o suscripciones. No hay escrituras anónimas.
Se guardan UUID de evento, anticipación elegida, idioma, consentimiento del dispositivo y
endpoint/clave pública de cifrado del navegador. VAPID privada sólo en entorno protegido.
No se usa el endpoint como identidad pública ni se expone en listados o logs.

Preferencia inicial apagada; permiso del SO sólo por acción explícita. Máximo 500 favoritos,
cinco dispositivos, tres pruebas/hora. Los proveedores permitidos son los endpoints HTTPS
oficiales de Google/Mozilla/Apple, sin redirección ni destinos privados. Sólo se envían títulos
de eventos actualmente públicos a dispositivos propios, con opción de baja y prueba.

El worker periódico procesa lotes limitados. El ledger único incluye favorito, instante de
inicio, tipo/cambio y dispositivo; reprogramar crea un nuevo recordatorio, cancelar/posponer
notifica el cambio y no envía el recordatorio anterior. Si el evento deja de ser público se
suprime su contenido. Entrega con lease, reintentos acotados y revocación 404/410. Una caída
entre aceptación del proveedor y confirmación local puede repetir la entrega; el mismo tag
reemplaza la notificación en el navegador. No se promete entrega exacta ni con dispositivo
apagado/permisos revocados. Historial 90 días, pruebas 1 día; baja elimina claves del dispositivo.

OpenAPI define rutas antes del código. Migraciones nuevas aditivas, ensayadas con datos
heredados. Timer propio por instancia con secretos y bases independientes; no comparte
notificaciones, claves ni preferencias entre producción y TEST. El aviso integral se actualiza.
