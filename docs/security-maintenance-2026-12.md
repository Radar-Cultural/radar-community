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
Las auditorías de esta revisión se ejecutaron con `pnpm audit --json` y pip-audit con
`--requirement backend/requirements-dev.txt --no-deps --disable-pip`. Este último modo
consulta los pins del archivo y se complementó con instalación completa y `pip check`.
Los informes temporales completos permanecen fuera de Git y no contienen credenciales.
