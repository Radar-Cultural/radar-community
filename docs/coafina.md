# Historia: CoAfina 2026 y el reto 09

Este documento conserva el contexto de la participación en el concurso. Sus roles, metas y
estados técnicos pertenecen a esa etapa y no describen la presentación comercial vigente.
Consulta [Radar Community](../README.md) y el [estado operativo](production-runtime.md)
para capacidades y controles actuales.

El reto consiste en probar cómo publicar y recopilar datos abiertos de eventos entre agendas
independientes. El reto propone comparar widgets, datos Schema.org integrados en sitios de terceros y archivos
estructurados descargables. Los festivales, giras y otros eventos complejos son un foco de la
prueba de concepto.

## Qué ofrece este repositorio hoy

- `backend/`: Django y DRF, modelos de eventos, catálogos, organizaciones y moderación;
  publicación editorial mediante Django Admin.
- `backend/openapi.yaml`: contrato de la API pública y de las operaciones privadas de sesión y
  aportación. Las publicaciones aprobadas tienen JSON, JSON-LD Schema.org, RDF/XML, iCalendar y
  ficha HTML.
- `frontend/`: portada, agenda, mapa y widgets Vue conectados a `/api/v1/` en el mismo origen;
  cuentas y aportaciones propias listas para pruebas locales, con publicación editorial en Admin.
- `postman/`: colección para comprobar el contrato con datos de prueba locales.

En desarrollo, Vite envía `/api` a Django mediante el proxy definido en `frontend/vite.config.ts`.
En los dominios actuales, Nginx sirve Vue y publica el backend bajo `/backend/`;
`/api/v1/` sigue disponible como alias legado. Consulta [estado de operación](production-runtime.md).
El estado de una función nueva no se deduce del despliegue anterior: su verificación se registra
en la [matriz del reto](coafina-backend-requirements.md).

## Contribuciones útiles para el reto

1. Crear sitios de prueba independientes que publiquen eventos reales autorizados o datos de
   demostración rotulados como tales, y documentar su licencia y procedencia.
2. Comparar los widgets configurables, microdatos Schema.org y archivo descargable según fidelidad, actualización,
   retirada, accesibilidad y costo de mantenimiento.
3. Modelar ejemplos verificables de festivales, giras y temporadas en un contrato antes de
   ampliar las escrituras. El contrato actual cubre eventos y programas básicos, con borradores
   privados y revisión editorial.
4. Probar consumidores externos contra el OpenAPI, incluidos errores, paginación y eventos
   retirados. El cursor actual `updated_since` no anuncia retiradas: es una brecha documentada.
5. Mejorar pruebas, accesibilidad, traducciones y documentación de importación con una issue
   concreta y una fuente de datos abierta comprobable.

El [inventario de brechas de la API central](radar-api-central-gap.md) explica identidad,
favoritos, recordatorios y sincronización pendientes. No abras escrituras anónimas ni copies
cuentas de Luna al prototipo.

## Equipo documentado

La reunión de coordinación del 13 de noviembre de 2026 identifica a Beat Estermann en producto,
Sergio Rubín Tecotl en desarrollo técnico, Sandra
Palacios como contacto con BUAP y Hackatón ARPA y Araceli Murillo De la Peña en asesoría de
mercadotecnia, señalada entonces como provisional. El plan de fase piloto
contiene otras funciones y nombres provisionales; la atribución pública debe actualizarse cuando
se confirmen directamente con las personas responsables.

## Primeros pasos

Sigue [desarrollo local](development.md), [contrato de API](api.md) y
[guía de contribución](../CONTRIBUTING.md). Abre una issue que indique qué método de intercambio
probarás, cuál es la fuente y licencia del conjunto de datos, qué respuesta esperas y cómo
verificarás publicaciones, cambios y retiradas.

El código y la documentación propios de Radar Community se publican bajo **CC BY 4.0**,
con el texto legal oficial completo en [LICENSE](../LICENSE). Las contribuciones siguen
[CONTRIBUTING.md](../CONTRIBUTING.md). Las dependencias, tipografías, fotografías y demás
materiales de terceros conservan sus licencias y atribuciones; los eventos, descripciones e
imágenes mantienen los derechos declarados por componente. La licencia del código no sustituye
la comprobación de procedencia y permisos de los datos intercambiados.
