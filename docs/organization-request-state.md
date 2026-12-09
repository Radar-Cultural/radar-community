# Estado privado de solicitudes de organización (#120)

## Comportamiento

El panel conserva el borrador en errores recuperables de guardado, envío y retirada. Antes de abrir otra solicitud, crear una nueva o cerrar un formulario con cambios sin guardar, pide confirmar el descarte mediante el diálogo nativo existente. Al cancelar, mantiene el texto y devuelve el foco al botón que abrió el diálogo. Tras confirmar, espera su cierre y enfoca el encabezado del formulario resultante.

Cada consulta y mutación lleva una versión de identidad y contexto. Una respuesta antigua no puede actualizar la pantalla después de cambiar de solicitud o de `userId`; las búsquedas también se invalidan al empezar otra solicitud, cambiar tipo o editar la consulta. Tras una lista privada, el panel comprueba una vez `/auth/me/` antes de aplicar las filas. Una identidad distinta o un 401/403 en una operación privada vacía la lista, el formulario, las búsquedas y los avisos. Cuando `/auth/me/` confirma otra identidad, `AccountPage` vuelve a consultar la cuenta; un 403 deja un reintento explícito y evita un ciclo de remontaje. Esta comprobación ocurre al consultar la lista, no detecta de forma instantánea un cambio en otra pestaña.

Una retirada confirmada por DELETE 204 actualiza de inmediato la fila y el detalle a **Retirada**. Si falla el GET posterior, el estado confirmado permanece visible y se ofrece reintentar la consulta. El detalle queda en lectura; no se concede acceso ni se publica la solicitud desde este flujo. Con el flag de recepción apagado siguen disponibles la lectura y la retirada que permita la API.

## Evidencia local

- Prueba roja: el componente de `HEAD` no mostró confirmación al sustituir una solicitud editada; `browser-tests/organization-request-state.mjs` falló en `dirty-switch-cancel-confirm-focus`.
- Prueba verde: el runner pasó 17 casos con una API ficticia interceptada por Chromium: descarte/cancelación y foco, búsquedas/listas/mutaciones antiguas, cambio de identidad, 403, errores y reintentos de PATCH/submit/DELETE, CSRF, DELETE 204 seguido de GET 503 y flag apagado. Las vistas 1440×900, 768×1024, 390×844 y 320×740 en claro y oscuro no tuvieron desborde horizontal ni errores JS dentro del fixture del componente; las capturas de `/tmp/radar-organization-request-state/evidence/` no prueban el tema global de la aplicación.
- Django real, base de pruebas SQLite efímera: `manage.py test apps.accounts.test_organization_requests` pasó 23 pruebas, 3 omitidas por PostgreSQL. No se usaron cuentas, correo ni bases de producción/TEST.
- `prettier --check .`, `eslint . --max-warnings=0`, `vue-tsc --noEmit` y `vite build` pasaron. El aviso preexistente de tamaño de MapLibre persiste.

Para repetir el runner local, usar `PLAYWRIGHT_MODULE=/ruta/a/playwright CHROMIUM_PATH=/ruta/a/chrome node frontend/browser-tests/organization-request-state.mjs` desde `frontend/`. Crea un fixture temporal de Vite con dependencias enlazadas y lo elimina al terminar. `ORG_PANEL_SOURCE=/ruta/a/componente.vue` permite comprobar una versión anterior sin editar el árbol. Los IDs y nombres del runner son ficticios; el CSRF simulado no es una credencial real.
