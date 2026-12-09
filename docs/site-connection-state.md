# Estado privado de conexiones de sitios

## Alcance

`SiteConnectionPanel` usa la identidad de `AccountPage` y descarta el estado privado al cambiar de cuenta, organización o conexión. Las respuestas de consultas y mutaciones sólo se aplican si siguen perteneciendo al contexto que las inició. Una lectura administrativa denegada (`401`, `403` o `404`) borra el secreto y los datos privados, y consulta de nuevo las membresías. Una mutación `404` aislada se muestra como error y obliga a comprobar el detalle; no prueba por sí sola que se haya perdido el rol.

El flag de integraciones controla creación, verificación, emisión y rotación. La consulta y revocación de conexiones y credenciales continúan disponibles cuando el servidor concede acceso y el flag está apagado. Apagarlo descarta inmediatamente el secreto mostrado en pantalla. Cambiar de pantalla no revoca automáticamente una credencial del servidor.

## Respuestas confirmadas y recuperación

Una emisión o rotación `201` ya ocurrió en el servidor. Si la consulta posterior falla por un error recuperable, el panel conserva el secreto de una sola visualización en el contexto autorizado y muestra el error de consulta junto con el éxito confirmado. Si la consulta deniega acceso, elimina el secreto y vuelve a consultar las organizaciones. Una revocación `204` se refleja localmente antes de refrescar el detalle; un fallo de refresco no presenta la credencial anterior como activa. Ninguna respuesta tardía vuelve a mostrar un secreto de otra cuenta, organización o conexión.

El panel no observa por sí solo cambios de rol hechos en otra pestaña. Los permisos se vuelven a comprobar en cada lectura o mutación y al recibir una identidad nueva desde `AccountPage`.

## Regresión local opcional

Desde `frontend/`, ejecutar `node browser-tests/site-connection-state.mjs`. Requiere Vite instalado y Playwright/Chromium disponibles. Si Playwright vive fuera del proyecto, indicar su módulo con `RADAR_PLAYWRIGHT_MODULE=/ruta/absoluta/index.mjs`; `RADAR_CHROMIUM_PATH` permite indicar Chromium. `RADAR_FRONTEND_ROOT` permite comparar un checkout base con el mismo runner. El script levanta Vite en un puerto efímero, intercepta todas las peticiones API con datos **FICTICIOS**, bloquea otras redes y limpia procesos/caché al salir. No consulta DNS ni usa credenciales reales.

El runner comprueba la rotación `201` seguida de flag apagado y detalle `403`, revocación con flag apagado, respuesta vieja tras cambiar de identidad, error tardío de paginación tras cambiar de organización, emisión `201` seguida de refresco `503`, los cuatro idiomas de los avisos nuevos y ocho combinaciones de 1440, 768, 390 y 320 px en claro/oscuro sin desborde. Genera JSON en `/tmp/radar-site-state-<pid>.json` o en `RADAR_SITE_EVIDENCE_PATH`, y capturas de estados **sin secreto** en `/tmp/radar-site-<ancho>-<tema>.png`. El JSON sólo registra presencia de elementos y rutas ficticias, nunca tokens.

La prueba no usa cuentas, DNS, backend ni proveedor reales. Un `201` o `204` ficticio confirma el manejo de respuesta en Vue, no el estado de un servidor de producción.
