# Marcadores de ficha y movimiento reducido — #104 y #107

La ficha exponía el único pin como botón sin acción: `EventLocationMap` no consume select.
El origen geolocalizado también podía arrastrarse aunque la ficha ignoraba pick. Ahora
`interactiveMarkers=false` representa ambos como imágenes con nombre, sin pressed, Tab,
selección o arrastre propio; el gesto llega al mapa. Pan, zoom y distancia siguen disponibles.
`CulturalMap` conserva true por defecto para la selección/grupos y el punto de búsqueda
del mapa general y widgets. Los cambios de prop recrean marcadores, cierran grupos y
restauran foco a un control útil cuando desaparece un marcador enfocado.

El contador de distancia ahora respeta tanto el ajuste de Radar como el del sistema al
empezar y durante la animación. El listener interno se limpia al desmontar. No se cambian
coordenadas, datos del servidor, permisos, imágenes, créditos o API. El nombre «Tu ubicación»
se incorpora a los catálogos EN/FR/PT. La traducción completa de la ficha es otro módulo #92.

## Pruebas y evidencia

- Tres pruebas nuevas renderizan MapFallback real con Vue SSR: pin/origen informativos,
  interacción/pressed conservados, grupo informativo y nombre escapado. No prueban eventos
  ni CSS. Node22 usa Vue/TypeScript existentes con un loader de pruebas; sin dependencias nuevas.
- Formato/lint/tipos y suite frontend de cuatro archivos pasan. Build conserva el aviso
  previo de tamaño MapLibre. La comprobación de CI se registra en el PR al observarla.
- Build real: ficha/mapa/widget × WebGL real/2D × 1440/768/390 px × claro/oscuro,36casos.
  HTTP200, pines presentes, renderer observado, sin pageerror o desborde global. Árbol AX
  confirma imágenes con nombre para el evento y origen, sin atribuirlo a un lector real.
- Arrastrar sobre origen mueve el mapa en ambos renderizadores. Selección por Enter,
  grupos, Escape y foco siguen funcionando en mapa/widget. No se alteraron los50registros
  del snapshot ni se simularon eventos para esos recorridos.
- Cinco casos de distancia en Vite y compilado: OS/Radar antes y durante, restablecer,
  finalizar y limpiar listeners. Ubicación ficticia; todo se calcula localmente.
- Fixture de componentes separada: false→true→false, botones, estado, pan/zoom y origen.
  Usa doble MapLibre limitado para rama imperativa y MapFallback real; no se presenta
  como otro WebGL real. Ese último se verificó en las pantallas compiladas anteriores.

Manifiesto compilado SHA256 `0b55fb064791c720fa8853864518e61401bb2391de6c443bcac0ce562432bf13`.
El navegador usó frontend5183 y backend8031 DEBUG/SQLite privado. Sólo el resolver de assets
original recibió configuración para leer el manifiesto, mediante un wrapper privado de
prueba. No es validación de configuración de producción o PostgreSQL; su guardia rechazó
correctamente DEBUG=False con SQLite y no se alteró. Tampoco hubo reescritura HTML/CSP.

## Límites y continuidad

Imágenes/teselas externas bloqueadas intencionalmente; no se verifica su disponibilidad.
403 anónimo de auth/me es esperado; no hubo otros errores HTTP locales inesperados.
Vite dev presentó un error previo del import worker (`e.endsWith is not a function`),
registrado como #108; el worker compilado respondió200 y WebGL real sí funcionó.
No se certifican lectores de pantalla, zoom nativo, Brave real o toda la UI.

Rama apilada sobre la corrección de coordenadas PR105, separada de #98/PR99 y de #92.
Evidencia sanitizada: `evidence/2026-12-09-event-location-interactions/`. Sin merge,
migración ni despliegue en TEST/producción. El objetivo general mantiene sus doce secciones.
