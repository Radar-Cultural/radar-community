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
| HIGH | Colaborar, nota de licencia | Licencia pendiente | CC BY4.0 existente y enlace a LICENSE | La frase anterior impedía conocer los permisos reales; no se relicencia código. |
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

416 pruebas SQLite (77,317s,16omisiones) y PostgreSQL18.7 (88,936s,2omisiones), check,
Ruff y ausencia de migraciones nuevas. Frontend pasa instalación fijada, formato, lint,
tipos, tres archivos de pruebas Node y build. Se mantiene el aviso previo de tamaño MapLibre.

Seis casos1440×900/768×1024/390×844, claro y oscuro: presentación, roles, navegación,
licencia y metadatos, sin desborde, errores JS/HTTP o escrituras de API. Ocho casos ES/EN/FR/PT
con movimiento reducido verifican cuerpo revisado, roles, licencia y portal Django; teclado
en el panel plegable, fragmentos iniciales y recuperación de un503 de GitHub simulado.
Dos casos compilados (escritorioES/móvilEN) comprueban assets, licencia y navegación.
Sólo tres seed_demo_events en SQLite aislada; no hay cuentas ficticias ni llamadas de envío.
Capturas de viewport revisadas separadamente del JSON. La evidencia local está en
`docs/evidence/2026-12-08-startup-presentation/`.

CI, ARM, servidor, Cloudflare y despliegue se consignarán tras observar sus resultados.
No hay migración o importación prevista; se conservan tablas, permisos y flags. La checklist
completa sigue incluyendo el módulo privado, el perfil ampliado de eventos complejos,
el piloto real, las fuentes autorizadas de Puebla, correo y continuidad.
