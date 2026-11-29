# Requisitos de backend del reto CoAfina

Fuente: [CoAfina 2026: reto de Radar Cultural](https://docs.google.com/document/d/1nytJc74GONRhOlhO1-fYRsCDfhlTR9vfsYsuAuayhDQ/edit),
leído completo, todas las pestañas, el 29 de noviembre de 2026. Se conservan las diferencias
entre obligaciones, recomendaciones y posibilidades; una referencia preliminar no se declara
estándar normativo ni una capacidad implementada.

## Trazabilidad

| ID | Nivel del reto | Resultado comprobable | Issue y estado de esta revisión |
| --- | --- | --- | --- |
| C01 | DEBE | Intercambio funcional entre sitios independientes, con identidad, procedencia y derechos | #21 y #23: integración autenticada implementada; fuente Luna y recopilación editorial en desarrollo. Despliegue Luna pendiente del propietario. |
| C02 | DEBE | Widget integrado y actualizado desde Radar, retirada sin fuga de contenido | #14 y #24: widget/API existentes; frontend prepara evidencia en otro origen. |
| C03 | DEBE | Publicación y recopilación de Schema.org en páginas | #24: JSON-LD existente; microdatos HTML añadidos desde la misma proyección pública. Recolector de archivos HTML en desarrollo; no ejecuta scripts. |
| C04 | DEBE | Publicación y recopilación de archivos estructurados descargables | #23 y #24: descarga JSON-LD pública paginada añadida al contrato; consumidor editorial y exportador Luna en desarrollo. |
| C05 | DEBERÍA | Comparar métodos y sus pérdidas, actualización, retirada, accesibilidad y operación | Comparación abajo; cada método requiere evidencia independiente. |
| C06 | DEBERÍA | Mostrar complementariedad Schema.org/Wikidata para eventos complejos | #15–#17 y perfil enlazado abajo. Jerarquías/funciones, obras y enlaces verificados existen; no se afirma cobertura total de exposiciones, repertorios o relaciones múltiples. |
| C07 | PUEDE | Consultas e intercambio por SPARQL | Artsdata ya fue fuente de la carga real de test. No se instala un endpoint SPARQL propio ni se escribe en Wikidata. |
| C08 | PUEDE | Perfil de aplicación para edición, presentación e intercambio y vacíos ontológicos | Perfil documentado y brechas de modelado identificadas; nuevas decisiones se registran en issues, sin inventar clases estándar. |
| C09 | Condición de los datasets | Acceso, contenido, licencia, formato y tamaño verificables | Luna declara esos metadatos en su exportador. Rights desconocidos impiden aplicar la revisión. Tamaño y conteos se miden sobre archivos reales; no se publican cifras supuestas. |

El importador no implica que se haya importado Luna en los dominios actuales. Tampoco se
equipara una prueba con un doble de DNS a una verificación de dominio real. Las pruebas y el
despliegue se registran por separado en la auditoría de backend.

**Decisión explícita del propietario (29-11-2026):** las ampliaciones de las issues #25–#29
(perfil ampliado, exposiciones, horarios de visita, repertorios y pertenencias múltiples)
quedan para la siguiente etapa. Esta entrega completa #23–#24 y las tres vías obligatorias,
sin modificar ahora esos modelos preliminares ni declarar implementadas sus capacidades.

## Tres vías distintas

| Método | Qué viaja y quién lo mantiene | Ventajas | Límites y retirada |
| --- | --- | --- | --- |
| Widget iframe | Vista del catálogo revisado servida por Radar dentro del sitio anfitrión | El anfitrión no conserva otra copia del evento; actualización central, poca configuración | Depende de disponibilidad y accesibilidad del iframe; no equivale a importar el catálogo del anfitrión. Revalida publicación en cada lectura. |
| Microdatos HTML / JSON-LD embebido | Campos Schema.org dentro de la ficha del sitio fuente; son dos sintaxis distintas | Conecta página legible e identidad estructurada; permite descubrimiento y extracción | Plantillas y propiedades pueden variar; no se ejecutan scripts. La copia debe revisarse y reconciliarse; ausencia de página no prueba retirada. |
| Archivo JSON-LD / exportador Luna | Página estructurada descargable con IDs, procedencia, estado y derechos por campo | Fácil de reproducir, validar, comparar y procesar por lotes; consumo independiente de UI | Paginación y fidelidad del perfil importan. Un archivo puede quedar obsoleto; sólo un recibo explícito revisado retira una ficha. No hay licencia global implícita. |

El archivo Radar es una **página viva** de todos los tipos de eventos públicos ordenada por UUID;
el cursor firmado dura una hora y mantiene origen/tamaño. No es una instantánea inmutable entre
peticiones ni un feed global de retiradas. Las integraciones de #21 sí ofrecen recibos durables
de sus propios vínculos. El consumidor nunca infiere retiradas a partir de un listado parcial.

## Roles y autoridad

El visitante consulta sin cuenta y recibe descubrimiento aleatorio. Una persona con cuenta
puede guardar gustos explícitos; el modo automático prioriza esos gustos y reserva exploración,
y el modo aleatorio temporal no cambia sus preferencias. No se importan gustos de Luna.

Quien aporta datos crea borradores propios o del equipo y los envía a revisión. Un editor de
organización no adquiere permiso de publicación. Sus administradores gestionan integrantes e
integraciones verificadas de su organización; las credenciales de sitios se muestran una vez y
se usan desde servidor, sin almacenamiento permanente en el navegador. El personal editorial
de Radar decide qué se publica y cómo resolver conflictos, derechos y retiradas.

La organización promotora, la que publica la ficha y la persona que la difunde pueden ser
distintas: se conservan sus funciones sin atribuir a un difusor la autoría del evento. Las cuentas,
permisos y decisiones de moderación son privados. La recepción pública continúa condicionada
a los datos legales reales; la lectura pública no necesita registro.

## Evidencia y condiciones externas

- Candidato inactivo inicial: 242 tests PostgreSQL, correctos; dos pruebas exclusivas de SQLite
  omitidas. Seis carreras de catálogo, equipos e integración ejecutadas expresamente: correctas.
- Descarga/microdatos: siete pruebas nuevas correctas en SQLite, con contrato, límites, derechos,
  ocultación de ancestros y escape de HTML. Falta integrarlas en la suite final.
- La nueva fuente Luna empieza sin autorizaciones de exportación asumidas. El propietario debe
  desplegarla y revisar los registros/derechos reales antes de una importación a test.
- No se copia ninguna base de datos de cuentas de Luna ni se cambia la BD de producción por
  una carga de prueba. La validación de migraciones usa clones nuevos y compara todas las filas.

Véanse [recopilación](harvesting.md), [modelo complejo](coafina-model-profile.md),
[auditoría](backend-issue-audit-2026-11-29.md) y [plan de PR y créditos](modular-pr-plan.md).
