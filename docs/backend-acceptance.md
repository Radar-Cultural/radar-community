# Verificación del backend por issue

El despliegue público posterior, autorizado el 29 de noviembre de 2026, se registra por
separado en [production-runtime.md](production-runtime.md). La matriz siguiente corresponde
a la entrega local y sus pruebas; no cierra issues ni sustituye la revisión de los cambios.

Alcance de esta entrega: backend de Community en `feature/back-front-update`, basada en el mismo
commit que `feature/radar-community-alpha`. Los cambios permanecen sin commit para revisión del
propietario, conforme a AGENTS.md. Ninguna comprobación local implica despliegue público.

| Issue | Implementación y evidencia concreta | Frontera o acción manual |
| --- | --- | --- |
| #5 Modelo interoperable | `events/models.py`, `architecture-events.md`, ejemplo JSON-LD ficticio; UUID, IANA, ubicación, atribución y accesibilidad explícitos | Publicar sólo programación real aprobada |
| #12 Identidad y contribución | Registro/login/logout, CSRF, rol difusor, borradores y envío moderado; `test_auth`, `test_contributions`, navegación de cuenta verificada | Responsable/contacto y textos legales definitivos; registro de producción deshabilitado |
| #13 Proximidad mundial | `nearby_views.py`, filtros geográficos/temporales acotados, coordenadas globales y funciones en curso con programa futuro; regresión en `api/tests.py` | Vue, proveedor de teselas y verificación pública permanecen fuera de este cambio backend |
| #14 Widgets | Configuración, selección de hasta 12 funciones, preview y generador Django `/widgets/`; `test_widgets` y flujo real en navegador a 390×844, 768×1024 y 1440×900 | El generador Vue existente no se modifica |
| #15 Eventos complejos | Festival multisede, gira París/Tokio, obra/producción por partes, serie semanal, reprogramación y tarifas; `test_complex_events`, migraciones compatibles, JSON-LD/RDF/ICS | Validación de Google se contrasta con sus reglas; no se promete elegibilidad en resultados enriquecidos |
| #17 Wikidata/LOD | Correspondencias y decisiones editoriales, búsqueda real acotada, candidatos sin publicar automáticamente, fallos seguros; `catalog/test_wikidata` y matriz LOD | No se escribe en Wikidata ni se importan imágenes; Artsdata/OLE requieren decisión de intercambio aparte |
| #18 Equipos | Membresías/invitaciones/transferencia/revocación, organizador separado de publicadora, descarte lógico auditado; `test_teams` y pruebas reales de concurrencia | Invitación de entrega manual; la membresía no concede publicación editorial |
| #19 Descubrimiento | Mezcla anónima estable, preferencias privadas optativas, explicación y exploración, cuotas y limpieza; `test_discovery` | La presentación «Para ti/Explorar» de Vue corresponde al trabajo frontend, no se cambia aquí |

#4 (licencia), #6 (alcance global), #7, #11, #16 y #20 contienen decisiones o trabajo de producto,
frontend o revisión humana. No se marcan como resueltos mediante cambios de backend. #20 conserva
el reporte al escribir usuario, sin una causa confirmada ni una corrección frontend autorizada.
La matriz acredita implementación local; cerrar las issues mediante un PR queda después de la
revisión y autorización para crear commits. No se han publicado cambios ni cerrado issues por inferencia.

## Integridad, contrato y ejecución

- Migraciones desde base limpia y sobre copia de SQLite existente, conservando columnas, UUID y
  los 28 eventos del origen. Las fixtures adicionales sólo viven en bases temporales de prueba.
- Comprobaciones Django, ausencia de migraciones pendientes y Ruff sin errores. La suite ejecutó
  152 pruebas en cada motor: SQLite omitió las tres específicas de concurrencia PostgreSQL;
  PostgreSQL18.7 omitió las dos específicas del sembrado DEMO de SQLite. Ambas terminaron sin
  fallos. Tras el ajuste final del filtro por lugar, las ocho pruebas de widgets volvieron a
  pasar en ambos motores y se verificó la selección real en navegador.
  `test_postgres_concurrency` usa transacciones/conexiones independientes para
  ciclos de jerarquía, último administrador e invitaciones consumidas una sola vez.
- OpenAPI3.1 validado y respuestas reales contrastadas por `api/test_contract.py`, incluidos nulos, ofertas, organizadores y resultados de descubrimiento; 41 operaciones inventariadas en `postman/coverage.json`: 19 lecturas y
  22 plantillas privadas. Ambas colecciones pasan lint. Las 19 consultas públicas ejecutan 35
  aserciones sin fallo en Gunicorn/PostgreSQL bajo `/backend`; la colección privada no transmite
  datos por defecto (cero bytes recibidos), y sus operaciones se prueban con Django.
- Dos Gunicorn temporales con `DEBUG=False`, `.env`, claves, cookies, estáticos y bases separados.
  Se comprobaron prefijo, manifiesto estático, capacidades cerradas, sesiones y CSRF. Se rechazó
  reproducir una cookie de una instancia en la otra, incluso renombrándola; el contenido de sus
  bases se comprobó independiente. Son procesos locales, sin modificar systemd, Nginx o Cloudflare.
- Esquema público con metadatos permitidos y sin consultas de usuarios; API HTML conserva JSON
  por defecto. Simulación de identidad con cuatro partículas observada; controles de detención,
  recorrido estático, tema, teclado y movimiento reducido comprobados. El generador muestra una
  selección real de dos funciones, iframe y código coincidentes, vacío y recuperación.
- Se consultó documentación oficial actual de Django5.2 sobre bloqueos, transacciones, despliegue
  y estáticos. SQLite no se usa como evidencia de bloqueos de PostgreSQL. Las restricciones de
  Google sobre fechas, estados y funciones individuales se contrastaron con Search Central.

## Operación que queda a cargo del propietario

Completar los `.env` privados, provisionar PostgreSQL y respaldos en el servidor, ejecutar las
migraciones/estáticos y arrancar cada Gunicorn en loopback; configurar manualmente Cloudflare y
el proxy conservando `/backend`, Host y protocolo. Programar limpieza de snapshots y comprobar
TLS, cookies y retiradas en ambos dominios. Véase [backend-domains.md](backend-domains.md).
Los datos legales y licencia no se inventan para habilitar producción.

## Fuentes oficiales

- [Django5.2: select_for_update y TransactionTestCase](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-for-update)
- [Django5.2: despliegue](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [Google Search Central: eventos](https://developers.google.com/search/docs/appearance/structured-data/event)
- [Schema.org: Event](https://schema.org/Event)
