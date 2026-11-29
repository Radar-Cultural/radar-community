# Revisión, PR modulares y créditos

El propietario pidió conservar todo el progreso y, al terminar requisitos y frontend, revisarlo
en PR separados antes de integrar en main. Este archivo es un plan de preparación; no acredita
commits, PR, push ni cierres de issues que no se hayan observado. Sigue vigente la revisión de
los cambios sin commit y la autorización explícita antes de confirmar.

## Separación propuesta

| Bloque | Contenido y dependencias | Referencias |
| --- | --- | --- |
| Modelo público | Contrato, estados/publicación, eventos complejos, derechos y exportaciones | #5, #15, #17, #24 |
| Cuenta y descubrimiento | Sesión/CSRF, preferencias, equipos, borradores y aislamiento | #12, #18, #19 |
| Sitios y comunidad | Contratos nuevos, integraciones verificadas y propuestas moderadas | #21, #22 |
| Recopilación | Fuentes autorizadas, importaciones revisadas y adaptación cultural Luna | #23; cambios Luna en su propio repositorio |
| Interfaz | Rediseño, clientes tipados, mapa, widgets, cuentas y presentación compleja | #7, #11, #13, #14, #16, #20 |
| Operación | Artefactos, pruebas PostgreSQL, migraciones conservadoras y despliegue Radar | Evidencia de servidor/Cloudflare y documentación |

Al preparar las ramas se revisarán dependencias reales y hunks compartidos; no se moverán
archivos completos que arrastren cambios ajenos. Ningún bloque se considera revisado por
pertenecer a esta tabla. Los cambios relacionados de contrato, privacidad y pruebas viajan con
su implementación. No usar reset/clean, sobrescribir checkouts ni reescribir commits para dividirlos.

## Créditos solicitados por el propietario

- **Abigail Narcizo — [Abigail0546](https://github.com/Abigail0546):** frontend.
- **Carlos Sotelo — [lakecg2](https://github.com/lakecg2):** participación parcial en backend.
- **[netobunobi](https://github.com/netobunobi):** apoyo en pruebas, DevOps y despliegues.

Los PR correspondientes deben reconocer estas contribuciones según su alcance. Esta atribución
solicitada no autoriza a suplantar cuentas ni inventar correos de autor o líneas Co-authored-by.
Los metadatos de autoría se acordarán con las personas responsables antes de crear commits.
