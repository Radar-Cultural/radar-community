# Extensión institucional opcional

## Frontera de instalación

Community funciona con `RADAR_INSTITUTIONAL_ENABLED=false`, su valor predeterminado. En ese estado no busca ni importa `radar_institutional`, no registra su aplicación, middleware o URLs, y no necesita sus tablas, credenciales ni código. El flag es independiente de `DEBUG`.

Al activar `RADAR_INSTITUTIONAL_ENABLED=true`, el arranque exige el paquete fijo `radar_institutional`. Si falta, falla con `ImproperlyConfigured` antes de atender solicitudes. El nombre del paquete, AppConfig, middleware y montaje de URLs son constantes del servidor; ningún parámetro de petición elige un módulo o ruta de importación. El montaje es `/institutional/` dentro de `BACKEND_PATH_PREFIX`, por ejemplo `/backend/institutional/`. Las rutas Community y sus nombres conservan su significado. El contrato visible está en `backend/openapi.yaml`, bajo `x-radar-optional-modules`.

El paquete institucional y sus permisos de instalación se mantienen fuera de este repositorio. Este hook no concede acceso a datos privados, no cambia la revisión editorial y no publica eventos por sí mismo. La extensión debe aplicar su propia autorización sobre la instalación antes de utilizar los helpers públicos. Una sesión o un identificador de fuente no equivalen a ese permiso.

## Selección de agenda pública

`organization_events(organization, selection)` conserva la agenda pública propia. La opción keyword `source_ids=` permite a una extensión ya autorizada solicitar eventos de hasta 20 identidades públicas de organizaciones. Se eliminan IDs repetidos; sólo se incluyen organizadores o publicadores verificados según `selection['role']`. Una lista vacía devuelve una agenda vacía. El helper sigue usando el filtro canónico de eventos públicos: borradores, retiradas y descendientes de ancestros privados no reaparecen. La lógica de período conserva grupos con funciones internas o descendientes públicos futuros.

El helper no concede permiso para consultar una instalación ni valida la titularidad de las fuentes elegidas: esas decisiones pertenecen a la extensión privada. No se añadieron endpoints públicos Community para aceptar `source_ids` desde una petición anónima.

## Comprobación aislada

Los módulos `radar_api.test_institutional_extension` y `apps.accounts.test_agenda_sources` comprueban la frontera con un paquete de prueba local, sin depender de que el paquete privado exista o no en el entorno. La prueba de flag apagado hace fallar cualquier intento de buscar el paquete; la de flag encendido simula ausencia explícita; la de montaje usa un stub local con AppConfig, URL y middleware ficticios, tanto con prefijo `/backend` como sin él. Las pruebas de agenda crean sólo organizaciones y eventos ficticios en la base de pruebas.

Comando desde `backend/` con entorno de pruebas propio:

```sh
python manage.py test radar_api.test_institutional_extension apps.accounts.test_agenda_sources
```

Estas pruebas verifican el hook Community y las invariantes públicas. No ejecutan la implementación privada, sus migraciones ni los permisos de instalación reales.
