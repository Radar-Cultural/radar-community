# Carga, recuperación y foco de recordatorios (#113)

La auditoría de `NotificationPanel.vue` encontró resultados vacíos antes de completar las lecturas, errores que persistían después de recuperarse y respuestas viejas que reemplazaban datos nuevos. Una consulta de guardados anterior a un DELETE confirmado podía hacer reaparecer visualmente ese evento; no lo volvía a insertar en el servidor.

Este módulo parte de PR #106 (`5616e8f`) y conserva su separación entre errores de servicio e invitado confirmado. No cambia API, permisos, sesión, CSRF, backend, datos editoriales ni transporte push. Se revisa el panel de recordatorios, no toda Mi cuenta.

## Cambios y archivos

- `frontend/src/components/NotificationPanel.vue`: estados loading/ready/error/guest, snapshot completo, versiones y desmontaje; reintento sin mensajes antiguos, sin listas vacías o servicio indisponible prematuros. Sólo se considera invitado un snapshot listo y sin identidad; los datos se publican sólo si la identidad confirmada se conserva.
- Las acciones esperan datos completos y bloquean activaciones repetidas mediante guards. Los botones en proceso conservan foco con `aria-disabled`; los campos siguen usando `disabled`. Al quitar una fila, el foco permanece cerca: siguiente fila, anterior o Actualizar. Si la persona ya movió el foco, no se le devuelve por la fuerza.
- La región `role=status` permanece montada. Los errores de lectura ofrecen Reintentar y la sesión vencida ofrece Mi cuenta. `aria-busy` se limita al formulario para no diferir los mensajes de la región viva. La prueba inspecciona semántica y teclado; no certifica anuncio hablado en un lector real.
- `frontend/src/api/notifications.ts`: un DELETE exitoso incrementa la revisión de mutaciones. Una lectura anterior detecta que su snapshot quedó obsoleto y vuelve a consultar antes de publicarlo. Un DELETE fallido conserva caché y carga actuales. Se mantienen paginación y límites; no hay tumbas que oculten futuras altas válidas del servidor.
- El checkbox conserva el control nativo de 20×20 y una etiqueta clicable de 44px, junto al texto. Deja de heredar el tamaño/padding de un campo de texto; usa el acento existente y no altera los demás formularios.
- Catálogos `frontend/src/i18n/{catalog,en,fr,pt}.json`: tres mensajes nuevos, con traducciones locales. Títulos y avisos aportados permanecen originales. La cobertura restante de #92 sigue abierta.
- `frontend/tests/saved-events.test.mjs` y `frontend/browser-tests/notification-panel.mjs`: pruebas del módulo y del componente real, respectivamente.

## Evidencia que discrimina el arreglo

La prueba Node directa ejecuta el módulo API real con fetch simulado. Antes: 12/14 pasan y dos fallan por reaparición de un guardado tras DELETE204 mientras espera la página uno o dos. Después: 14/14 pasan, incluida la preservación de caché/carga ante DELETE503. No se cambia la expectativa para aceptar el defecto.

El mismo runner de navegador versionado falla sobre la base y pasa con el parche. Monta el componente real mediante Vite y usa únicamente respuestas FICTICIAS: carga retenida, 503, recuperación, invitado confirmado sin continuar GET privados, un solo DELETE con foco conservado y respuesta tardía después de desmontaje. Los permisos push y service worker están prohibidos por centinelas; no hay backend, cuentas, correos o red externa. Los ocho hitos después del arreglo están en la evidencia JSON.

Comandos de la prueba opcional, desde `frontend/`:

```bash
RADAR_PLAYWRIGHT_MODULE=/ruta/al/toolbox/node_modules/playwright/index.mjs \
RADAR_CHROMIUM_PATH=/ruta/al/chromium \
node browser-tests/notification-panel.mjs
```

Si Playwright y su navegador están disponibles con su resolución normal, esas variables son opcionales. `RADAR_FRONTEND_ROOT=/ruta/otra-copia/frontend` permite comprobar la base con el **mismo** runner. `RADAR_NOTIFICATION_EVIDENCE_PATH=/tmp/resultado.json` fija la salida. Usa puerto efímero y caché nueva que limpia al salir. No añade dependencias, cambia el lockfile ni forma parte de `pnpm test` o CI.

La prueba Node incluida en CI se puede leer sin la agrupación por archivo mediante:

```bash
node --experimental-strip-types tests/saved-events.test.mjs
```

## Revisión de interfaz

Stack y convenciones: Vue3, CSS del proyecto y tokens de `base.css`/`flows.css`; se conservan `AGENTS.md` y la identidad vigente. El informe sigue `better-interface` y sus seis dominios. Los resultados son locales, con dobles de API; no se infieren métricas de usuarios reales ni conformidad WCAG integral.

| Dominio         | Evidencia inspeccionada                                                                    | Resultado y límites                                                                                                         |
| --------------- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| Accesibilidad   | Carga, error, recuperación, guest, PATCH/DELETE; teclado, nombres AX y foco en ambos temas | Guards y recuperación comprobados; lector hablado, contraste del anillo y zoom nativo no verificados.                       |
| Layout          | 1440×900, 768×1024, 390×844 y estrés 320; carga/datos/error                                | Sin desborde global observado. La fixture no prueba header fijo ni RTL de toda la aplicación.                               |
| Escritura       | Cada estado y mensaje nuevo ES/EN/FR/PT, errores de carga y datos FICTICIOS                | Se eliminan afirmaciones prematuras. Errores de mutación, fechas y duraciones heredados siguen en #92.                      |
| Tipografía      | CSS heredado, texto visible y controles a 320px                                            | Sin texto truncado en la muestra; no prueba de Safari/iOS, síntesis de todas las fuentes o resize nativo 200%.              |
| Color           | Diez pares sólidos por tema, calculados desde estilos renderizados                         | 4,89:1–18,79:1. No cubre anillo de foco, controles inactivos, toda la cuenta o todos los fondos.                            |
| UI y movimiento | Estados de espera/éxito/error, foco, botones temporalmente inactivos                       | Sin nueva animación; los botones en proceso no aplican el movimiento de hover. No se certifican todos los efectos globales. |

| Severidad | Dominio          | Ubicación                                     | Antes                                                                                  | Después                                                                                  | Impacto                                                                                                                     |
| --------- | ---------------- | --------------------------------------------- | -------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| HIGH      | Escritura/estado | `NotificationPanel.vue:31` y plantilla        | Anuncia vacío/servicio caído sin resultado confirmado; mantiene error viejo tras éxito | Estado de carga/error explícito y reintento, mensajes antiguos limpiados                 | Evita confundir consulta fallida con pérdida de guardados o ausencia de datos.                                              |
| HIGH      | Estado de datos  | `api/notifications.ts:45`                     | GET viejo publica un guardado quitado mediante DELETE204                               | Revisión de mutación invalida ese snapshot y fuerza lectura nueva                        | No contradice una eliminación confirmada ni altera el servidor.                                                             |
| MEDIUM    | Accesibilidad    | `NotificationPanel.vue:69` y acciones de fila | Deshabilitar o quitar el control deja foco en BODY                                     | Foco conservado durante la espera y próximo control al quitar fila; no roba foco externo | Mantiene el lugar de trabajo con teclado. Se presenta como mejora comprobada, no como fallo automático de un criterio WCAG. |

Veredicto **Block para la aprobación integral del panel**: los hallazgos de #113 están corregidos, pero la auditoría encontró #114 por separado: al fallar DELETE del dispositivo actual, la limpieza local puede anunciar revocación sin confirmación en Radar. Es una tarea posterior disponible, no un bloqueo global del objetivo. Lector real, zoom nativo, cobertura restante de idiomas y demás pantallas tampoco tienen aprobación integral.

Referencias primarias: [W3C sobre mensajes de estado](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) y [orden del foco](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html). La intención de esos criterios orienta la implementación; la presencia de ARIA no demuestra por sí sola su cumplimiento.

## Validación y alcance de entrega

Formato, lint, tipos, cuatro archivos de pruebas Node y build pasan localmente. Persiste el aviso previo de tamaño del chunk MapLibre. Prueba API focal 14/14 y runner real de navegador correctos. La revisión responsive recorre seis combinaciones de tamaño/tema, errores independientes en settings/dispositivos/avisos, estado vacío confirmado y soporte push ausente/servicio indisponible por separado.

Los PATCH/DELETE de las pruebas son dobles locales en memoria, con CSRF ficticio y una única escritura por doble activación. No se solicitó permiso push, se registró service worker, envió correo ni operó una API real. El componente real también se compiló dentro de la fixture y pasó seis casos de carga/datos/refresh, error/reintento y sesión vencida a 390px en ambos temas. Esa prueba funcional precede al último ajuste de checkbox. Tras ese CSS se volvió a compilar la fixture: cuatro casos 320/390×ambos temas comprueban casilla 20×20, etiqueta 44px, clic en texto/teclado, foco visible y reflujo, sin PATCH. El hash final de NotificationPanel.vue es `231845a7eeaca88b6c9c50410a8cdc3f488225a610d3be7f58c6c8dad2485e4e`. Esto prueba un componente compilado, no la app completa ni configuración de producción. CI se registrará al observarlo por separado.

No hay migraciones ni despliegue a TEST/producción. No se afirma que toda la UI, la entrega de notificaciones o las doce áreas del objetivo estén terminadas.
