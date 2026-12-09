# Contexto privado de equipos e invitaciones (#117)

El panel conservaba un enlace de invitación preparado al cambiar el rol o desaparecer una membresía. Al volver a recibir un rol administrador, podía mostrar de nuevo ese enlace anterior. Además, los errores y el final de carga de consultas del equipo A podían alterar la vista del equipo B. Una operación sobre otro integrante seguida de una pérdida externa de administración dejaba controles obsoletos después de que la API negara las lecturas siguientes.

No se reprodujo una evasión de permisos del servidor. Los botones de cambiar rol o revocar acceso no se muestran para la propia membresía; el escenario de interfaz es un cambio efectuado por otra persona administradora. La API permite transferir administración y luego degradarse o retirarse, conservando otro administrador activo.

## Comportamiento del cliente

Cada lectura comprueba usuario, selección y secuencia antes de modificar datos, errores o carga. Cambiar equipo, permisos o verificación, cerrar la gestión, cambiar usuario o desmontar el componente invalida el contexto anterior. Se eliminan listas privadas, confirmaciones pendientes, datos del formulario y el enlace de un solo uso; recuperar administración exige una consulta nueva y no recupera el secreto descartado.

Una lectura administrativa denegada con 401/403/404 cierra la gestión y vuelve a consultar las membresías propias. No se confunde un 403 de una escritura pausada ni un 404 de un integrante inexistente con pérdida del rol: esas operaciones conservan su error específico. Las respuestas tardías de invitaciones y cambios de integrantes no generan avisos ni enlaces en otro contexto. Eso no afirma que una operación ya aceptada por el servidor se haya deshecho.

El enlace sigue únicamente en memoria de la pantalla privada. No se guarda en storage ni se añade a una URL de consulta. La copia explícita al portapapeles sigue disponible; sus respuestas tardías tampoco modifican otro contexto. Los campos de una invitación quedan deshabilitados mientras se envía. El aviso de cambio de acceso está disponible en español, inglés, francés y portugués.

No hay cambios de API, modelo, migraciones, roles, permisos editoriales, política de invitaciones o entrega de correo. Se conservan paginación, sesión y CSRF, y las operaciones de retirada admitidas con las contribuciones pausadas.

## Pruebas reproducibles

`backend/apps/api/test_teams.py` incorpora tres contratos:

- Con un segundo administrador, la degradación propia devuelve una membresía de edición, actualiza la lista propia y deniega las lecturas administrativas.
- La revocación propia devuelve acceso inactivo, desaparece de la lista propia y no permite consultar integrantes.
- El último administrador no puede degradarse, revocarse ni salir; los rechazos no cambian la fila ni añaden auditoría de una operación que no ocurrió.

Son pruebas de API, no controles nuevos en la UI. Los 16 casos del módulo pasan en SQLite aislado. La auditoría privada inicial también ejecutó seis casos adicionales de aislamiento, caducidad, destinatario, reutilización y contribuciones pausadas. SQLite no certifica bloqueos simultáneos de PostgreSQL.

El runner opcional `frontend/browser-tests/team-context.mjs` monta el componente Vue real con Vite y respuestas FICTICIAS. No necesita modificar dependencias ni el lockfile. Desde `frontend/`:

```bash
RADAR_PLAYWRIGHT_MODULE=/ruta/al/toolbox/node_modules/playwright/index.mjs \
RADAR_CHROMIUM_PATH=/ruta/al/chromium \
node browser-tests/team-context.mjs
```

La evidencia distingue API simulada de la prueba local con Django real. Nunca incluye tokens, contraseñas ni capturas de un enlace abierto. No se solicita correo ni se usan personas u organizaciones reales. El runner es opcional fuera de CI; las comprobaciones de backend y calidad habituales continúan en CI.

## Límites de entrega

Este bloque forma parte de #18 y de la auditoría #92; no completa ninguno de esos alcances. La entrega real por correo, la aceptación del piloto por otra organización y la decisión de Producto sobre roles siguen pendientes. La validación de una superficie no certifica toda la interfaz, lectores de pantalla o todos los navegadores. El alcance vigente es local y CI, sin merge ni despliegue a TEST/producción.

## Integración real local

Se hizo un recorrido adicional en Chromium con el formulario Vue, Django, dos sesiones y CSRF reales, en una SQLite nueva y privada. Una cuenta FICTICIA preparó una invitación manual; otra administradora la degradó con PATCH 200. Al volver a consultar gestión, las lecturas administrativas fueron denegadas y la UI cerró gestión, enlace y formulario, mostrando la membresía de edición. El intento de degradar al último administrador devolvió 400. Restaurar el rol con PATCH 200 devolvió la gestión sin resucitar el enlace. Hubo cero errores JS; la comprobación de storage no encontró el token. La base terminó con dos administradores, un editor y una invitación pendiente: el cierre de la pantalla no finge revocación remota.

La prueba usó sólo cuentas/organización FICTICIAS y direcciones `@example.test`. Registro, correo, propuestas e integraciones estaban apagados. Puertos 8040/5194 y procesos temporales propios se cerraron tras comprobar PID, UID y carpeta; la caché propia se retiró y la base y credenciales ficticias se conservaron privadas. No se usaron procesos 8000/5173 ni datos del entorno del propietario. Este recorrido precede al último ajuste de foco; las comprobaciones de foco del candidato final se registran por separado.

## Foco al perder acceso

El navegador mueve el foco a body al deshabilitar el botón Confirmar durante una petición. Cuando cambia el acceso, su botón de origen deja de existir. El panel conserva el origen antes del envío y espera el cierre nativo del diálogo, en vez de contar ticks de Vue o usar una espera arbitraria. Enfoca su encabezado sólo cuando el elemento anterior desapareció o quedó dentro del diálogo cerrado y no se eligió otro control. Escape sin cambios conserva la restauración normal. No se modificó el componente de diálogo compartido.

La restauración se programa después de modificar el estado: un `nextTick` iniciado antes podría ejecutarse sin esperar el render que retira el control. El mismo guard cubre botones de la lista propia retirados al sustituirla por un indicador de carga. Las comprobaciones de foco no toman como destino externo un botón que va a desaparecer; un control estable fuera del panel conserva el foco.

## Verificación del candidato final

El runner pasa catorce hitos; el mismo primer caso falla sobre main `34f3493` porque las respuestas antiguas de A contaminan la carga de B. El archivo versionado permite repetirlo con Playwright externo. Además comprueba valores y nombres de claves en localStorage y sessionStorage sin imprimir el secreto ficticio.

La matriz final cubre 1440×900, 768×1024, 390×844 y 320×900, claro y oscuro, con componente real y API ficticia. La pérdida de autoridad cierra gestión y devuelve el foco al encabezado después del cierre nativo; Escape devuelve el foco al disparador. Una lectura denegada sin diálogo y una actualización de lista tampoco dejan foco en body. Un control estable externo conserva el foco. El aviso se comprobó en cuatro idiomas; no hubo desbordamientos ni errores JS en esos recorridos.

| Aspecto | Cobertura de este bloque |
| --- | --- |
| Accesibilidad | Teclado, Escape, foco retirado, foco externo y nombres existentes; no certifica lector de pantalla ni zoom nativo |
| Distribución | Ocho combinaciones de tamaño/tema; gestión, diálogo y aviso sin desbordamiento |
| Textos | Aviso completo en ES/EN/FR/PT; no cambia nombres o contenido del catálogo |
| Tipografía | Conserva el sistema existente; legibilidad inspeccionada en capturas |
| Colores | Conserva tokens; inspección clara/oscura, sin nueva auditoría integral de contraste |
| UI y movimiento | Conserva controles y animación existentes; corrige carga, estados y foco; no rediseña otras pantallas |

[Evidencia de navegador ficticio](evidence/2026-12-09-team-context/browser-fixture.json), [integración Django local](evidence/2026-12-09-team-context/django-local.json) y [matriz visual](evidence/2026-12-09-team-context/visual-fixture.json). Las capturas representan datos ficticios sin enlaces de invitación abiertos:

![Gestión tras perder acceso, escritorio claro](evidence/2026-12-09-team-context/desktop-light.png)

![Gestión tras perder acceso, móvil oscuro](evidence/2026-12-09-team-context/mobile-dark.png)

Formato, lint, tipos, tres archivos Node y build pasan; permanece el aviso previo del tamaño MapLibre. Ruff, Django check y ausencia de migraciones nuevas también pasan. Hash de TeamPanel final: `867288184944e5aeea79cce3bc995b74e074d52593bcaf6631dfcf32adbb745d`. Este resultado no acredita correo real, PostgreSQL simultáneo, TEST, producción ni el resto de superficies de #92.
