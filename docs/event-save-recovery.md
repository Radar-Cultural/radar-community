# Recuperación del control de guardados — #102

La auditoría de ficha reprodujo dos estados engañosos: un 503 de sesión se interpretaba
como visita anónima y un fallo de settings/guardados dejaba un error sin reintento, con
posible formulario incompleto. El 403 real de visita anónima conserva su enlace de acceso.

`notifications.ts` distingue 401/403 de red/429/5xx. Publica guardados y ajustes juntos
cuando termina la lectura; conserva el snapshot de la misma cuenta ante un refresco
fallido, limpia datos si se desconoce/cambia la identidad y descarta cargas antiguas.
`EventSaveControl.vue` muestra carga, error y Reintentar; no ofrece controles sin datos y
devuelve el foco a la acción disponible tras reintentar, sin robarlo al abrir la ficha.
No cambia endpoints, permisos, notificaciones del servidor ni la base de datos.

## Evidencia

- Prueba regresiva del módulo real: el código anterior falla con «Missing expected
  rejection» ante 503. Once casos nuevos pasan tras el cambio: guest/logout, fallos y
  reintento, páginas incompletas, cambio de identidad, snapshot, deduplicación y carreras.
- Node 22 CI usa el loader de pruebas con TypeScript ya instalado; no hay dependencias
  nuevas. El loader sólo adapta la ejecución en Node: no reemplaza la lógica del módulo.
- Suite frontend de cuatro archivos, formato, lint, tipos y build correctos en el checkout
  final. El aviso MapLibre de tamaño de chunk es preexistente. CI se registra en el PR
  cuando se observe; no se infiere desde estos resultados locales.
- Veinticuatro recorridos Vue: 1440/768/320 px × claro/oscuro × visita anónima, fallo de
  sesión, fallo de ajustes y fallo de guardados. Los tres errores ofrecen reintento,
  recuperan estado sin recargar y devuelven foco al enlace o summary. Sin pageerror ni
  desborde global. Los fallos y la identidad son dobles explícitos de lectura, no cuentas
  reales; el caso anónimo consulta el 403 real del backend local.

La ejecución final usa Django8028/Vite5180 normales y SQLite privada. Se descartó un
primer arnés que reescribía el origen de scripts en una respuesta interceptada: Chromium
bloqueó esa combinación por espacio de red loopback. No se relajó CORS/CSP del producto.
Imágenes externas se bloquearon deliberadamente; no se afirma su disponibilidad.

Evidencia sanitizada: `evidence/2026-12-09-event-save-recovery/`. El JSON-LD y la sede de
funciones se mantienen en #98/PR99, y las coordenadas del mapa en #103. No se fusionó ni
desplegó este código. La auditoría completa de Radar sigue abierta.
