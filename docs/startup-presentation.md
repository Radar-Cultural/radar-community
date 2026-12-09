# Presentación de Radar como plataforma (#91)

La portada y Colaborar describen el producto y su colaboración vigente. README ofrece un
recorrido de agenda, mapa, cuenta, organizaciones e intercambio, y separa Community del
módulo Institutional privado aún en desarrollo. Se conservan referencias y evidencias del
concurso en documentación identificada como histórica, sin borrarlas ni cambiar su licencia.
No se anuncia una institución contratada, un precio o una alianza por tener un widget.

Los roles proceden de la coordinación documentada: producto, coordinación técnica, enlace
con BUAP y coordinación de mercadotecnia. Se retiró la condición provisional que el acta ya
había sustituido. Los nombres y créditos existentes permanecen, sin inferir participaciones
societarias, permisos editoriales o integrantes nuevos.

## Revisión de texto

| Severidad inicial | Ubicación | Antes | Después | Motivo |
| --- | --- | --- | --- | --- |
| HIGH | Colaborar, nota de licencia | Licencia pendiente | CC BY 4.0 existente y enlace a LICENSE | La frase anterior impedía conocer los permisos reales; no se relicencia código. |
| MEDIUM | Portada, Colaborar y README | Presentación como reto y guía de jurado | Plataforma y recorrido de evaluación; historia aparte | Evitar presentar una convocatoria terminada como actividad actual. |
| MEDIUM | Datos del equipo y notas | Mercadotecnia provisional | Coordinación documentada | Reflejar el acuerdo sin inventar nuevos cargos. |
| MEDIUM | Arquitectura, AGENTS e inventario | Guardados/notificaciones/backend aún pendientes | Implementación, flags y operación diferenciados | Evitar decisiones técnicas basadas en información ya superada. |
| MEDIUM | Cuerpo principal de Colaborar | Texto fijo en español | Catálogos locales, estados, atributos y fechas por idioma | Dar coherencia a las superficies modificadas. |

Approve para las superficies anteriores inspeccionadas: no quedan hallazgos HIGH allí.
Los formularios y modales compartidos de aportaciones, otras rutas y sus estados siguen en
la auditoría [#92](https://github.com/Radar-Cultural/radar-community/issues/92). Este reporte
no aprueba cobertura nativa de elementos no inspeccionados. Datos de eventos, nombres de
personas, títulos de issues y descripciones de repositorio mantienen su idioma original.

## Navegación y funcionamiento

La navegación actual usa `#comunidad` y `#trabajo-abierto`. Las dos anclas anteriores se
conservan sin texto visible y se resuelven después de montar Vue: la prueba inicial encontró
que la presencia del elemento no bastaba para desplazar un URL antiguo. No se leen otros
fragmentos ni se modifica el flujo de pruebas privadas de cuenta.

Fechas de GitHub reciben el idioma activo; el helper conserva una interfaz pura con valores
por defecto para sus consumidores. Mensajes de contador y consulta usan placeholders. No
se traducen los valores aportados por GitHub ni se simula su contenido. La prueba local
reproduce campos públicos observados en respuestas reales, excluyendo metadatos privados de
credencial o permisos; eso no demuestra disponibilidad anónima de GitHub en producción.

## Verificación local

416 pruebas SQLite (77,317 s, 16 omisiones) y PostgreSQL 18.7 (88,936 s, 2 omisiones), check,
Ruff y ausencia de migraciones nuevas. Frontend pasa instalación fijada, formato, lint,
tipos, tres archivos de pruebas Node y build. Se mantiene el aviso previo de tamaño MapLibre.

Seis casos 1440×900/768×1024/390×844, claro y oscuro: presentación, roles, navegación,
licencia y metadatos, sin desborde, errores JS/HTTP o escrituras de API. Ocho casos ES/EN/FR/PT
con movimiento reducido verifican cuerpo revisado, roles, licencia y portal Django; teclado
en el panel plegable, fragmentos iniciales y recuperación de un 503 de GitHub simulado.
Dos casos compilados (escritorioES/móvilEN) comprueban assets, licencia y navegación.
Sólo tres seed_demo_events en SQLite aislada; no hay cuentas ficticias ni llamadas de envío.
Capturas de viewport revisadas separadamente del JSON. La evidencia local está en
`docs/evidence/2026-12-08-startup-presentation/`.

## GitHub y servidor

[PR93](https://github.com/Radar-Cultural/radar-community/pull/93), fuente
`f72bde68cd9fb66ff21c3199975caa931aa3241d`, se integró mediante squash como main
`3122cb2cdaa2d1e64307bf8afbadcbdec7bcb412`. CI de
[PR48228105652](https://github.com/Radar-Cultural/radar-community/actions/runs/48228105652)
y [main48228446352](https://github.com/Radar-Cultural/radar-community/actions/runs/48228446352)
observados correctos: workflow `.github/workflows/ci.yml`, SHA correspondiente y ambos jobs.
Se utilizó sólo el bypass de revisión autorizado; no se cambiaron reglas de protección.
Backend/frontend de main coinciden con el candidato congelado. En Raspberry ARM,
Python 3.13/PostgreSQL 17:416 pruebas, 95,370 s, dos omisiones, base aislada; rol sin CREATEDB.

Release `20261208-startup-f72bde6`,363 archivos. SHA256 del archivo:
`6430f92e5ec3b07e36d2639765f1d1d82ed13f4cdadb049606f02cd42d37da49`;
manifiesto `de2ee59c80c6c7b6c452bd4dc420ba8874d2ad950d30b20162f0a25731a51d1f`.
Respaldo fresco, activación TEST, revisión pública y después producción. No hubo migraciones,
importaciones, cuentas de prueba o cambios de permisos. Permanecen 258 eventos TEST y 50 de
producción. El operador sólo sustituyó STATIC_ROOT: nueve flags, versión del aviso y las
demás líneas privadas conservados. Timers de retención de solicitudes siguen enabled/active.
Nginx, Cloudflare y otros despliegues no se modificaron; R2 aplazado y cron operativo pausado.

## Dominios públicos

Seis casos por dominio: 1440×900/768×1024/390×844, claro y oscuro. Presentación, roles,
fragmentos previos, navegación y enlace de licencia correctos, sin desborde, errores JS/HTTP
inesperados ni escrituras de API. Licencia en inglés también comprobada en móvil. Capturas
de viewport inspeccionadas. Catálogo200 conserva 258/50; cabeceras Cloudflare/DYNAMIC y
TEST/noindex observadas. Este recorrido usa el dominio real, sin reproducir GitHub localmente.
La comprobación adicional espera a que termine la consulta de issues; los resultados y las
respuestas del proveedor se registran separados de la revisión responsive. En ambos dominios,
repositorio, releases, CI e issues respondieron 200 y se mostraron 25 issues públicas reales.
Los servidores propios 8020/5190/5192 quedaron cerrados; no se operó sobre 8000/5173.

La evidencia pública y de operación está junto a la local en
`docs/evidence/2026-12-08-startup-presentation/`. Estas lecturas no prueban entrega de correo,
aprobaciones humanas, push o carga masiva. La checklist completa sigue activa: módulo
privado, perfil ampliado de eventos complejos, piloto real, fuentes autorizadas de Puebla,
cobertura nativa restante #92, correo y continuidad.
