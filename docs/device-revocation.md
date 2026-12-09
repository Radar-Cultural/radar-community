# Confirmación de revocación y cierre de sesión (#114)

El dispositivo actual podía mostrar «Dispositivo revocado» aunque Radar hubiera respondido 503 y conservara el registro. `disconnectThisDevice()` capturaba ese error, quitaba la suscripción local y terminaba sin comunicar el resultado remoto. El panel interpretaba cualquier resolución del helper como éxito. Cerrar sesión espera ese mismo helper antes de llamar al logout: convertir simplemente el error remoto en una excepción bloquearía ese flujo.

## Cambio compatible

- `api/notifications.ts` devuelve `{ serverRevoked, localCleared }`. Son resultados del cliente, no campos de una API HTTP nueva. Sólo una mutación aceptada confirma revocación en Radar; errores de CSRF, red, 404 o 503 no lo hacen. Un identificador ausente no permite adivinar el registro remoto.
- La limpieza local continúa de forma independiente y devuelve su resultado ante errores conocidos de storage/registro/suscripción. Logout puede continuar porque esos fallos se representan en el resultado; el consumidor no depende de que ambos sean positivos.
- Se captura la suscripción original antes de esperar el DELETE. Un guard conserva una conexión nueva que cambie durante la espera y no borra su identificador. El panel pasa el id seleccionado explícitamente, para no sustituirlo por otro dispositivo recién conectado.
- `NotificationPanel.vue` anuncia exactamente lo confirmado. Si la revocación no se confirmó, conserva la fila y ofrece reintento. Tras limpiar el id local, el reintento actúa remotamente sobre esa fila. Si Radar revoca pero falla la limpieza local, lo explica y remite a ajustes del navegador.
- Para otro dispositivo no se toca la suscripción local. Storage no disponible no impide intentar la revocación remota del registro seleccionado. Una confirmación remota quita sólo esa fila de la lista ya cargada; no añade otro GET que pueda ocultar el resultado con un error posterior. Actualizar avisos conserva la lectura autoritativa completa.
- Cinco mensajes completos en ES/EN/FR/PT, sin traducir contenido de avisos o eventos. No se cambian preferencias generales, permisos del navegador, CSRF, sesiones, backend ni notificaciones de otra aplicación.

`unsubscribe()` resuelto con false significa que la suscripción ya estaba desactivada; no es un fallo que deba producir una advertencia. Un rechazo sí deja la limpieza sin confirmar. Se sigue la [definición de Push API de W3C](https://w3c.github.io/push-api/#dom-pushsubscription-unsubscribe). Esta distinción no confirma por sí sola el DELETE en Radar.

## Pruebas que distinguen el arreglo

`frontend/tests/device-disconnection.test.mjs` ejecuta el módulo real con fetch, storage y service worker FICTICIOS. Los seis casos iniciales fallaban antes y pasaron con el resultado explícito. Se amplió a diez casos para comprobar: 204 con CSRF/credentials; 503 y red; 404 de CSRF sin DELETE y 404 de DELETE sin éxito falso; ausencia de id o SW/registro/suscripción; errores locales; false ya inactivo; respuesta tardía con una conexión nueva y objetivo seleccionado distinto del tracking actual.

La regresión de respuesta tardía también falló antes del guard: un DELETE pendiente acababa borrando el id de una conexión nueva. Ahora el registro seleccionado se revoca y la conexión nueva permanece. No se toca una suscripción nueva ni se la declara desconectada.

El runner versionado `frontend/browser-tests/notification-panel.mjs` falla sobre la base de este módulo (`dbd138d`, donde #113 ya estaba corregida): el panel muestra éxito falso tras 503. Con el arreglo mantiene la fila, muestra lo no confirmado y permite DELETE204 al reintentar; también comprueba advertencia de limpieza y mensaje en cuatro idiomas. La prueba usa Vue y el componente reales, y sólo API/suscripciones FICTICIAS. No crea permisos ni registra service workers.

Comandos desde `frontend/`:

```bash
node --experimental-strip-types tests/device-disconnection.test.mjs
RADAR_PLAYWRIGHT_MODULE=/ruta/al/toolbox/node_modules/playwright/index.mjs \
RADAR_CHROMIUM_PATH=/ruta/al/chromium \
node browser-tests/notification-panel.mjs
```

Playwright es una herramienta opcional externa, sin cambio de dependencias o lockfile. El runner de navegador no forma parte de CI; sus variables y limpieza están documentadas en el comentario inicial. Las pruebas Node sí forman parte de `pnpm test`.

## Navegador, evidencia y límites

Se probaron 37 casos con API/suscripciones ficticias: nueve escenarios en 320/390, claro/oscuro, más logout de `AccountPage` real con siete paneles hijos simulados. Se verificaron veinte representaciones de los cinco mensajes en cuatro idiomas. No es una prueba de la aplicación completa ni de entrega push real.

Esas comprobaciones preceden al último guard de conexión cambiante. Sobre los archivos finales se repitieron los dos flujos afectados: 503→reintento204 y logout con fallo local/remoto. Ambos pasan sin pageerror. Hash final del panel 513bde86dd39690b542b55abed6cd0804fcef2b6b35862e269c91b439f3f234c; cliente notifications.ts bc0d9ebcb038c9405eaeb3aabc0b1c1f24fa0d11c6bbcb40eaf92ca2f10dd0a9. Los diez casos Node incluyen el nuevo guard. La ejecución final del mismo runner pasa doce hitos, incluidos los mensajes en cuatro idiomas. Formato, lint, tipos, cinco archivos Node y build pasan; persiste el aviso previo de tamaño MapLibre. Manifiesto del build completo 471c517161fee38286bd540b6f79af3513541da8096c1485fed9175ffec92dc5 (sin afirmar prueba de navegador de toda la app).

Se conservan el foco y los guards de #113. No se solicitó permiso push, creó una suscripción real, registró service worker ni envió correo. Todos los PATCH/DELETE son dobles en memoria; no se accedió a una cuenta o dispositivo real. Los servidores temporales se cerraron.

La issue #114 no se declara cerrada antes de integrar el PR. El alcance actual es local/CI: sin merge, migraciones, despliegue o datos de TEST/producción. La entrega real de push, lectores, zoom nativo y la auditoría de las demás superficies siguen pendientes. El informe de #113 conserva su advertencia histórica sobre esta issue; sólo la combinación con este módulo corrige ese hallazgo.
