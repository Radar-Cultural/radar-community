# Hoja de ruta de Radar Community

Esta página distingue lo implementado en el árbol local de lo que ya está operativo. Las issues
de GitHub son la fuente de seguimiento de cada cambio; una marca local no implica despliegue.

## Disponible en el código local

- Catálogo público paginado de eventos reales aprobados, catálogos y organizaciones verificadas;
  ficha HTML, JSON, Schema.org, RDF/XML e iCalendar.
- Portada editorial, agenda filtrable, mapa con búsqueda por punto y cercanía temporal, y widgets
  configurables que consumen sólo la API pública.
- Cuenta de navegador con sesión y CSRF, perfil difusor, borradores propios y envío a revisión.
  Django Admin conserva la decisión de publicación y la verificación de organizaciones.
- Eventos presenciales, en línea e híbridos con país, coordenadas cuando corresponde, enlace en
  línea obligatorio cuando corresponde y zona IANA del horario.
- Series, festivales, funciones y obras con identidad estable; conciliación humana de Wikidata.
- Equipos con invitaciones, roles, revocaciones y auditoría; descarte lógico de borradores.
- Preferencias privadas y descubrimiento aleatorio anónimo o por gustos declarados.
- Generador y widget en Django Templates con selección de eventos y atribución.
- Pruebas locales de permisos, CSRF, aislamiento, concurrencia PostgreSQL y dos instancias Gunicorn.

El backend está desplegado en ambos dominios; la entrega actual se activó exclusivamente en test. Véase [estado operativo](production-runtime.md). Registro y contribuciones se desactivan por defecto en
producción. Los tres eventos DEMO sólo existen en SQLite con `DEBUG=True` y no son programación
real.

## Antes de abrir contribuciones y cuentas de producción

1. Licencia del código/documentación propios aprobada: CC BY 4.0; conservar los avisos de terceros.
2. Identificar responsable, domicilio, contacto de derechos, finalidades, retención y terceros;
   publicar aviso integral y términos definitivos antes de habilitar registro.
3. Aprobar proveedor de teselas y política de registros de consultas geográficas; comprobar
   atribución, cuotas y rendimiento móvil.
4. Revisar accesibilidad con teclado, lector de pantalla, zoom y mapa con teselas reales. Comprobar
   el frontend con backend desplegado, dominio y cookies de mismo origen.
5. Desplegar Django con PostgreSQL, Gunicorn y rutas Nginx aisladas conforme a
   [despliegue](deployment.md), con autorización y respaldo.

## Capacidades posteriores

- Sincronización explícita de eventos retirados para Luna y otros consumidores.
- Identidad compartida entre agendas, favoritos, asistencia, recordatorios y
  notificaciones con consentimiento y permisos por persona. Consulta
  [brechas de la API central](radar-api-central-gap.md).
- Reportes por API y colaboración adicional entre autores; los equipos de organización ya están disponibles localmente.
- Mantener comprobaciones externas y medir tráfico real; el despliegue test ya incluye eventos reales revisados.
