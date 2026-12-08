# Portada local y carrusel accesible (#66)

Decisión del 8 de diciembre de 2026. La portada usa el catálogo público y la sesión de
Radar; no crea identidad ni preferencias paralelas. OpenAPI precede al código. El
descubrimiento general no cambia.

## Orden y alcance

Por defecto se priorizan funciones públicas vigentes cuyo recinto activo declara Puebla
como localidad y MX como país. No se adivina ciudad por IP ni título. Dentro de cada zona
se aplican gustos explícitos habilitados y exploración; sin gustos, el orden es aleatorio.
La prioridad local se aplica antes del límite de 500 candidatos. Si faltan locales se
completa con otras zonas, con explicación visible. Las cuotas de diversidad pueden
producir páginas menores al máximo para no adelantar lejanos sobre locales pendientes.
Los gustos de portada también preceden ese muestreo. Si las coincidencias llenan el
límite, se reserva un quinto de candidatos para explorar alternativas de la misma zona,
sin desplazar eventos locales por lejanos ni superar los 500 candidatos del recorrido.
Ese límite no equivale a 500 filas leídas por SQL: el muestreo requiere ordenar el
conjunto elegible. Su capacidad con tráfico masivo necesita mediciones e índices
específicos; las pruebas de esta entrega no son una prueba de carga de producción.

La persona puede pulsar «Usar mi ubicación» o volver a Puebla. El navegador pide precisión
normal y redondea coordenadas a dos decimales; el servidor también las redondea. Sólo se
conservan en memoria de la pantalla hasta salir o volver a Puebla. No hay permiso
automático, escritura de perfil ni localStorage. Los snapshots de 15 minutos conservan
orden, IDs y explicaciones generales, no coordenadas ni distancias. Las consultas pueden
figurar en logs de operación, conforme al aviso. No se envía ubicación a un proveedor de
mapas desde la portada. Si el permiso se deniega o falla se mantiene la selección previa.

## Interacción

Una lista semántica con scroll nativo sustituye la cinta duplicada automática. Admite
gesto táctil, arrastre con ratón, barra, foco y anterior/siguiente. Los enlaces sólo se
cancelan cuando realmente hubo arrastre. El desplazamiento respeta movimiento reducido.
No hay tarjetas clonadas con controles duplicados ni movimiento continuo.

## Verificación local del 8 de diciembre

- Suite completa: 328 pruebas en SQLite (10 omisiones específicas del motor/entorno) y
  PostgreSQL 18.7 temporal (dos omisiones del sembrado SQLite), sin fallos. No se usaron
  las bases del servidor. Ruff, check y comprobación de migraciones pasan; no hay migración.
- Regresiones nuevas: Puebla antes de 500 candidatos, gustos antes del muestreo,
  exploración entre coincidencias, diversidad sin adelantar lejanos, precisión acotada,
  validación de parámetros, cursor privado y retirada entre páginas. Contrato HTTP real
  contrastado con OpenAPI para ambos contextos.
- Frontend: instalación congelada, formato, lint, tipos y build correctos. Se conserva
  el aviso anterior por tamaño del chunk de MapLibre; no se añadieron dependencias.
- Chromium 159: 1440×900, 768×1024 y 390×844 en claro/oscuro, sin desborde ni errores JS
  o HTTP inesperados. Arrastre con ratón, salida/reentrada del puntero, gesto táctil,
  controles, Inicio/Fin y movimiento reducido. Si todas las tarjetas caben, no se fuerza
  desplazamiento. Se comprobó permiso denegado, vuelta a Puebla y sesión con gustos.
- La ubicación de París fue simulada mediante el permiso nativo del navegador; API,
  sesión y CSRF fueron reales sobre SQLite aislado. Sólo se usaron los tres eventos
  seed_demo_events, rotulados DEMO. No se importó ni publicó programación real.
- Evidencia: [resumen](evidence/2026-12-08-home-discovery/summary.json) y
  [recorridos](evidence/2026-12-08-home-discovery/browser-review.json).

## Publicación pendiente

Rama feature/local-discovery-hero e issue #66. El propietario revisó y autorizó el commit
y PR el 8 de diciembre; también autorizó desplegar cada bloque completo sin una nueva
confirmación. La evidencia anterior corresponde a comprobaciones locales. PR/CI y
activación coordinada se registran por separado después de observar sus resultados.
