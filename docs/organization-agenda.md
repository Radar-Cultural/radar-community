# Perfiles y agenda pública de organizaciones (#85)

Decisión registrada antes del código. Community mantiene las identidades y fichas canónicas.
El directorio Vue enlaza perfiles HTML renderizados por Django. Su URL lleva el prefijo del
backend configurado, igual que las fichas actuales. No necesita cambios en Nginx ni otra aplicación.

## Consulta y atribución

Sólo se muestran organizaciones verificadas. La agenda distingue quién organiza realmente
un evento y quién difunde su información como organización publicadora. Una ficha vinculada
por ambos papeles aparece una vez. Todos los eventos salen de `Event.objects.public()`,
incluidas las comprobaciones de visibilidad de sus ascendientes.

| Filtro | Comportamiento |
| --- | --- |
| `role` | `organizer`, `publisher` o `all`; por defecto cualquiera de los dos papeles. |
| `period` | `upcoming`, `past` o `all`; por defecto próximos y en curso. |
| `event_kind` | `occurrence`, `series` o `festival`; por defecto funciones y actividades. |
| `q` | Texto de título, resumen o descripción; máximo 120 caracteres. |

Próximos considera inicio, fin y programa interno todavía vigentes. Para agrupaciones,
también considera funciones descendientes públicas hasta tres niveles; conserva la fecha
original del grupo. Las cancelaciones siguen visibles con su estado. No se inventan fechas.
El orden es estable por inicio e ID, con inicio descendente para pasados. La API pagina entre
1 y 100 resultados; el perfil HTML muestra 12 por página.

## Identidad y privacidad

`Organization` añade `public_url`, `events_url` y `schema_url`. El esquema conserva el mismo
`urn:uuid` y sólo publica equivalencias `sameAs` revisadas. Un candidato Wikidata permanece
privado. La página ofrece una imagen OG de marca y nombre, sin inventar logos ni descargar
fotografías. Una organización verificada no implica una alianza con Radar ni permisos editoriales.

Contactos, integrantes, autores privados, permisos y auditoría no aparecen en DTO, HTML,
JSON-LD, OG o sitemap. Ni la sesión ni la pertenencia amplían esta lectura. Retirar la
verificación devuelve 404 en perfil, agenda, esquema y OG; `no-store` también cubre los errores.
Las descripciones son texto escapado y los enlaces externos admiten sólo HTTP(S).
La consulta no modifica gustos o ubicación ni crea un historial en la cuenta. Los parámetros
viajan en la URL y pueden figurar en los registros técnicos, sujetos a la conservación del sitio.

Los filtros y páginas adicionales llevan `noindex, follow`; el perfil base es el canónico.
Los datos y licencias de cada evento permanecen en su ficha de origen.

Alta, reclamación, transferencia y publicación editorial se revisan aparte bajo #18. Este
módulo no crea organizaciones o eventos reales, no activa autenticación externa y no requiere
migraciones ni importaciones. El contrato autoritativo está en `backend/openapi.yaml`.

## Verificación local

La suite de 392 pruebas pasa en SQLite (70,061 s, 13 omisiones) y PostgreSQL 18.7
(81,771 s, dos omisiones). Veinte pruebas focales finales cubren también el límite real de
100, retirada de OG/HTML/esquema y revisión/retirada de Wikidata con proveedor **SIMULATED**.
Ninguna equivalencia de fixture se publica en el catálogo real. Las consultas no crecen por fila.

Frontend pasa instalación fijada, formato, lint, tipos, pruebas Node y build, con el aviso
existente de tamaño del chunk de MapLibre. Seis recorridos de directorio y perfil
(1440/768/390, claro y oscuro) comprueban paginación, búsqueda, vacío, limpieza, papeles,
periodos, fechas del dispositivo, fotos al entrar en el viewport, tema, teclado, JSON-LD y OG.
Ocho casos adicionales de ES/EN/FR/PT y movimiento reducido, dos sin JavaScript y dos de
503 → 200 e imagen fallida conservan navegación y fichas. Sin desbordes ni errores JS.
Sólo tres eventos `seed_demo_events` y organizaciones FICTICIAS en SQLite aislada.

Se recompilaron los catálogos Django desde el catálogo fuente vigente, incluidas entradas
previas que aún no estaban en los archivos generados. Los informes JSON están en
[la carpeta de revisión](evidence/2026-12-08-organization-agenda/).
CI, ARM y despliegue siguen pendientes; un build local no los acredita.

Fuentes: [Organization](https://schema.org/Organization) y
[CollectionPage](https://schema.org/CollectionPage).
