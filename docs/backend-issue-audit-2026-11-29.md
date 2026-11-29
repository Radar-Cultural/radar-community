# Auditoría completa de issues e integración del backend

Auditoría iniciada el 29 de noviembre de 2026 desde todas las issues públicas del repositorio,
sin filtrar por etiquetas. La instantánea inicial contiene 16 issues abiertas, #4–#22
(excluidos números que corresponden a PR u otros registros no presentes). Cada fila se
contrasta con el cuerpo y sus criterios, no sólo con su título. Este documento no declara
cerradas issues en GitHub ni sustituye la revisión de los cambios sin commit.

El propietario autorizó desarrollo paralelo coordinado con el frontend, despliegue de la última
versión sin push y, después de aclararlo, migraciones **aditivas verificadas conservando datos**.
No autoriza borrar, restaurar encima o reemplazar las bases existentes. El frontend se coordina
con el chat «Rediseñar Radar Cultural»; no se reconstruye a partir de una versión anterior.

## Inventario y evidencia por contrastar

| Issue | Relación con backend y criterio comprobable | Trabajo y comprobación |
| --- | --- | --- |
| #4 Licencia | Decisión de licencia del repositorio, fuera de implementación backend | El propietario autorizó explícitamente CC BY 4.0 para código y documentación propios; LICENSE y CONTRIBUTING actualizados. |
| #5 Modelo interoperable | Modelos, campos mínimos, IANA, procedencia, Schema.org | Arquitectura y pruebas existentes; se amplía validación de precios contra expansión de exponentes y rangos de coordenadas en modelo. |
| #6 Alcance Community | Documentación de sujetos, funciones y frontera con Institutional | Contrastar inventario central con capacidades nuevas; no incorporar otro producto ni copiar datos de Luna. |
| #7 Descubrimiento | Contratos de filtros, lista, detalle, carga/vacío/error | Verificar agenda Vue contra API y estados reales, incluyendo modo aleatorio inicial. |
| #11 CoAfina | Integración de búsqueda, filtros, paginación y recorridos públicos | Verificar build actual y dominios; conservar criterio de revisión/commit/PR pendiente de autorización. |
| #12 Identidad/contribución | Sesión, CSRF, permisos por objeto, borradores y revisión | Pruebas y navegador aislado; conservar registro público cerrado cuando faltan datos legales reales. |
| #13 Mapa/proximidad | Geometría mundial, tiempo, límites y paginación | Corregir caja longitudinal que excluía puntos dentro de 500 km a latitud 80°; probar polos y antimeridiano. |
| #14 Widgets | Selección pública acotada, configuración, preview, retirada | Contrastar generador Vue y backend, iframe y ausencia de datos privados. |
| #15 Eventos complejos | Jerarquía, cambios de fecha, ofertas, publicación y exportaciones | Suite existente y pruebas cruzadas de retirada de ancestros; revisar límites seguros de tarifas. |
| #16 UI de eventos complejos | Tipos y renderizado de campos reales de backend | Detectados huecos en CulturalEvent y fallback EventPage; agente frontend integra agrupación, funciones, estados y tarifas. |
| #17 Wikidata/LOD | Búsqueda acotada, conciliación humana, salida sólo verificada | Pruebas de sugerencia → verificación → retirada y privacidad; no escritura a Wikidata ni importación de imágenes por QID. |
| #18 Equipos | Membresías, invitación, revocación, atribución y aislamiento | Suites de roles y concurrencia; organización no hereda publicación editorial. |
| #19 Gustos/aleatoriedad | Cursor estable, prioridad explícita, exploración y privacidad | Corregidos espacio exploratorio, elegibilidad con programa futuro e idiomas sin distinción de mayúsculas; confirmar recorrido real con cuenta. |
| #20 Bloqueo al escribir usuario | Investigar posible causa backend y recorrido actual | No hay causa backend demostrada; frontend informa confirmación del propietario de que el bloqueo actual ya no ocurre. Verificar login/registro sin declarar una causa inventada. |
| #21 Sitios bidireccionales | App integrations, permisos por organización, dominio, credenciales, propuestas y cambios | Contrato/ADR previo; implementación completa y pruebas, revisión independiente y migración aditiva nueva. Panel Vue coordinado. |
| #22 Propuestas nativas | App proposals, autoridad, CSRF, moderación, dedupe, cuotas y conservación | Contrato/ADR previo; servicio/API/Admin y migración aditiva de dos tablas. Interfaz nativa conserva enlaces GitHub y estados reales. |
| #23 Fuente Luna y recopilación | Nueva app harvesting CLI/Admin y exportador Luna separado | Contratos previos, autorización editorial, cuarentena, revisión e idempotencia. No se importa a las bases actuales hasta despliegue y revisión de la fuente real. |
| #24 Tres métodos CoAfina | Widgets, microdatos HTML y archivos descargables | Microdatos/JSON-LD desde la misma proyección pública y archivo paginado; comprobaciones y parser de entrada en revisión cruzada. |
| #25 Perfil de aplicación | Cardinalidades, semántica y alcance de las referencias | Propuesta documentada en coafina-model-profile.md; decisiones explícitas antes de ampliar modelos. |
| #26 Exposiciones | Date frente DateTime, ExhibitionEvent e inicio desconocido | Issue creada con criterios; el modelo vigente aún no representa todos estos casos. |
| #27 Horarios de visita | Apertura de recinto, vigencias y excepciones | Issue creada; no equiparar programa interno con Schedule ni inventar disponibilidad 24 horas. |
| #28 Obras y repertorios | Relaciones entre obras, varias obras y créditos | Issue creada; work FK única conserva el alcance actual, sin conformidad completa con el PDF. |
| #29 Pertenencias múltiples | Gira, festival y temporada simultáneos | Issue creada; hacen falta reglas de autoridad, visibilidad y ciclos antes de alterar parent. |

## Puertas de verificación

- Revisar cada diferencia y cada operación de migración antes de ejecutar: no `--fake`,
  borrados de migraciones, eliminación de filas ni cambios de AUTH_USER_MODEL.
- Formato, lint, check, detección de migraciones y suite Django; PostgreSQL real para bloqueos
  y carreras, en una base temporal separada. Una prueba SQLite no acredita esos bloqueos.
- Contrato OpenAPI completo, referencias y respuestas nuevas; actualizar clientes e inventario.
- Frontend: instalación congelada, formato, lint, tipos y build; verificar en navegador los
  flujos de sesión, gustos, mezcla inicial, paginación y formularios nuevos con API real.
- Capturar una instantánea estable del código ya probado. Preparar release fuera de los
  checkouts del servidor; no reset, clean, commit, push ni sobrescritura del trabajo concurrente.
- Respaldar y probar migraciones sobre copia con datos; comparar filas existentes antes/después.
  Sólo entonces aplicar adiciones a producción/test y activar ambos releases correspondientes.
- Comprobar HTTPS, frontend/estáticos, API, sesión/CSRF, exportaciones y separación de dominios.
  Revisar estado real Cloudflare y no reactivar el cron del monitor pausado por el propietario.

La evidencia final y el identificador del release se incorporarán al completar las pruebas.
Hasta entonces, ni este inventario ni los tests parciales acreditan que el objetivo esté terminado.

## Evidencia intermedia observada

Candidato inactivo inicial `20261129-backend-issues-candidate1`: suite PostgreSQL de 242 pruebas
correcta, dos tests exclusivos SQLite omitidos; seis carreras ejecutadas explícitamente sin
omisiones, correctas. En un clon nuevo de la base test se conservaron 37 tablas y 688 filas
originales, con cero cambios/borrados y 103 eventos. Se añadieron ocho tablas y 45 filas de
permisos/migraciones; producción y test activas no se modificaron en esa validación.

La nueva recopilación posterior requiere repetir suite y gate. En revisión independiente se
detectó expansión excesiva de referencias JSON-LD antes del bloqueo y normalizaciones ambiguas;
se corrigen con presupuestos globales, rechazo explícito y pruebas antes del freeze.

Se guardó una copia privada verificada del progreso de ambos repositorios, con patch de archivos
seguidos, archivos nuevos y hashes, en el directorio local privado de respaldos de Radar. No
incluye secretos, bases, uploads o cachés y no crea commits ni modifica staging. La separación de
los PR y los créditos pedidos están en [el plan modular](modular-pr-plan.md).
