# Mantenimiento de dependencias — 8 de diciembre de 2026

Trabajo de #75. Se aplican versiones corregidas publicadas por sus mantenedores,
conservando contratos, datos, interfaz y controles de acceso. No hay migración nueva.

| Paquete | Antes | Ahora | Uso en Radar |
| --- | --- | --- | --- |
| Django | 5.2.13 | 5.2.20 | API, páginas canónicas y administración; se conserva 5.2 LTS. |
| cross-spawn | 7.0.6 | 7.1.2 | Herramientas de desarrollo vía ESLint. |
| minimatch | 10.2.6 | 11.0.10 | Selección de archivos de herramientas ESLint/TypeScript. |
| typing-extensions | Sin pin transitivo | 4.16.0 | Queda fijado en ambos locks para la resolución Python 3.11. |

Se regeneraron ambos locks Python con uv, manteniendo las demás versiones. Se conserva
`psycopg[binary]` y su paquete binario fijado. La instalación en una venv separada pasa
`pip check`; no se sustituyó el entorno Python de los servidores locales del usuario.

El rango publicado de las herramientas todavía utiliza minimatch 10, por lo que se
configura una excepción acotada a versiones anteriores al parche 11.0.10. Se conserva la
política existente de edad mínima de paquetes. Node 22 sigue soportado. La excepción
se podrá retirar cuando todos los padres utilicen una versión corregida por sus rangos.
La comparación de ESLint antes/después cubre los mismos 71 archivos, sin avisos ni errores;
no se da por buena una ejecución que haya dejado de inspeccionar parte del proyecto.

## Evidencia local

- Instalación congelada, formato, lint, tipos, prueba geométrica y build correctos.
  Se mantiene el aviso previo por tamaño del chunk MapLibre. Los 91 archivos compilados
  del frontend son idénticos byte a byte a la release anterior del mapa.
- Ruff, Django check, comprobación de migraciones y comprobación de despliegue pasan.
  Se mantienen únicamente las dos excepciones HSTS ya documentadas; no se amplían.
- Suite completa: 328 pruebas SQLite, 10 omisiones específicas; 328 en PostgreSQL 18.7
  temporal, 2 omisiones del sembrado SQLite. Sin fallos. No se usaron bases del servidor.
- Auditoría npm completa: 0 avisos conocidos. pip-audit sobre los 37 paquetes fijados de
  desarrollo: 0 vulnerabilidades conocidas en la consulta de esta fecha. No equivale a
  una garantía frente a problemas nuevos ni sustituye permisos, moderación o límites.
- Chromium 159, 1440×900/claro y 390×844/oscuro: portada, mapa WebGL/2D y ficha Django con
  JSON-LD, sin desborde ni errores JS/HTTP inesperados. Frontend compilado 5180 y ficha
  en Vite 5181 sobre Django 5.2.20/8009 y SQLite aislado. Sólo los tres seed_demo_events rotulados
  DEMO; coordenadas de prueba locales, ninguna importación o publicación real.
  La ficha con DEBUG usa assets de Vite; el modo manifest de producción se prueba en
  la suite y se verificará en el servidor al activar. No se oculta un 404 de desarrollo.

[Resumen](evidence/2026-12-08-security/summary.json) y
[navegador](evidence/2026-12-08-security/browser-review.json).

Browser plugin no disponible en esta sesión; Playwright temporal, sin dependencia nueva
en la aplicación. Esta sección no declara CI, activación, entrega de correo o cierre de
avisos GitHub: cada estado se comprobará al observarlo.

## Fuentes y reproducción

Notas oficiales: [Django5.2.20](https://docs.djangoproject.com/en/5.2/releases/5.2.20/),
[cross-spawn7.1.2](https://github.com/moxystudio/node-cross-spawn/releases/tag/v7.1.2) y
[minimatch11.0.10](https://github.com/isaacs/minimatch/releases/tag/v11.0.10).

Los comandos generadores están en los encabezados de cada lock. Se usa Python 3.11
como objetivo de resolución, conservando las versiones existentes salvo las indicadas.
Las auditorías de esta revisión usaron pip-audit 2.10.1 y se ejecutaron con `pnpm audit --json` y pip-audit con
`--requirement backend/requirements-dev.txt --no-deps --disable-pip`. Este último modo
consulta los pins del archivo y se complementó con instalación completa y `pip check`.
Los informes temporales completos permanecen fuera de Git y no contienen credenciales.


## Publicación observada

[PR #76](https://github.com/Radar-Cultural/radar-community/pull/76) integrado con CI
verde como `e54480c5fe82ae902e8977ea4ffda1321998507d`; CI de main también correcto
([workflow](https://github.com/Radar-Cultural/radar-community/actions/runs/48184558119)).
GitHub devolvió cero avisos Dependabot abiertos después de integrar, sin descartarlos
manualmente. Es el estado observado en esta fecha, no una garantía permanente.

La release `20261208-security-aed9448` está activa en TEST y producción. Antes de activarla,
la suite completa pasó también en ARM/Python 3.13/PostgreSQL 17: 328 casos, 2 omisiones, 81 s,
en una base aislada. El respaldo local completó correctamente. Se activó primero TEST
y después producción; se conservaron los 258/50 registros y todos los flags. No hubo
migración ni importación. Sólo cambió la ruta de estáticos de cada release.

Ambos dominios pasaron las seis combinaciones Chromium 1440/768/390, claro/oscuro:
mapa avanzado/2D, filtros, cantidad/paginación, puntos sin recortes, radio de 500 km y widget
oscuro. Brave temporal también verificó WebGL/2D. Ficha canónica real: 200 y JSON-LD;
assets compilados 200, OG de evento 200, slug ausente 404 y formulario Admin 200. API no-store,
Cloudflare DYNAMIC, OG PNG de portada/mapa y TEST noindex se conservaron. No se crearon
cuentas ni se modificaron eventos en los recorridos públicos.

[Evidencia ARM](evidence/2026-12-08-security/arm-tests.json),
[TEST](evidence/2026-12-08-security/public/test.json),
[producción](evidence/2026-12-08-security/public/production.json),
[Brave](evidence/2026-12-08-security/public/brave.json),
[HTTPS](evidence/2026-12-08-security/public/https.json) y
[fichas canónicas](evidence/2026-12-08-security/public/canonical.json).

Artefacto SHA256: `b6ef23642f3df660f3c4dfc9be472b810ed21c1bae8c2b1eb9dc8df151b8b79f`.
Manifiesto SHA256: `27edd1861c115016fb5582b3a64d250fe3b0618595cdfa4e1366a4454ab806f5`.

No se modificaron Nginx, Cloudflare, unidades systemd ni otros despliegues; sólo se
reinició cada servicio específico de Radar. El cron de alertas sigue pausado y R2
aplazado. El envío transaccional de cuentas no forma parte de esta activación.
