# Acceso a agendas institucionales

Implementa #127 sobre el enlace opcional de #121/PR #123. El contrato público añade
`institutional_enabled` a `GET auth/capabilities/`: expresa disponibilidad de la
instancia, sin datos de personas, equipos, instalaciones ni condiciones comerciales.
No acredita autorización individual. Servidores anteriores pueden omitirlo; el cliente
lo interpreta como apagado.

Mi cuenta ofrece una sección para cuentas personales cuando esa capacidad está
activa. Si falta verificar correo, explica el requisito y enlaza a su panel. Con correo
verificado abre la interfaz Django del mismo backend configurado. No precarga agendas
ni depende del paquete privado durante el build público. El portal incluye un acceso
condicional con la misma aclaración de permisos. No se modifican los roles canónicos
ni las reglas privadas de la aplicación opcional.

La instalación y habilitación siguen siendo operaciones explícitas. No se habilita
ningún servicio, canal, cuenta o proveedor como parte de esta navegación.

## Rutas y desarrollo

En `radarcultural.mx` y `test.radarcultural.mx` la navegación utiliza
`/backend/institutional/`. En desarrollo reutiliza `VITE_BACKEND_PORTAL_URL`, la misma
base del portal API; acepta una base con o sin barra final y conserva su prefijo.
Si Django usa un puerto propio, configura tanto `API_PROXY_TARGET` para las consultas
Vite como `VITE_BACKEND_PORTAL_URL` para los enlaces HTML. Por ejemplo, con Django sin
prefijo en `127.0.0.1:8060`, ambas bases son `http://127.0.0.1:8060/`.
El enlace institucional abre Django directamente; no depende de que el servidor Vite
intercepte esa ruta. No añadas credenciales a estas variables públicas.

## Validación

El PR se apoya en la rama de #123 para que el diff no repita su implementación. CI
mantiene sus jobs y permisos `contents: read`, pero escucha también PR con base
distinta de main; `push` continúa limitado a main. No cambia reglas de protección,
permisos de repositorio o despliegue. El [filtro de ramas de GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)
se aplica a la base del PR, por lo que el filtro anterior omitía estos controles.

El runner opcional `frontend/browser-tests/institutional-navigation.mjs` monta App,
AccountPage y sus hijos reales en Vite con API y destino institucional FICTICIOS.
Pasan catorce escenarios: capacidad ausente, apagada o 503, cuenta heredada de
organización, error de identidad, correo no verificado, seis tamaños/temas,
teclado a 320 px y entrada/salida con CSRF. No solicita instalaciones privadas.
Se ejecuta desde `frontend/` con un Playwright externo y Chromium instalados:

```sh
PLAYWRIGHT_MODULE=/ruta/a/playwright \
CHROMIUM_PATH=/ruta/a/chromium \
node browser-tests/institutional-navigation.mjs
```

El recorrido real separado usó Django y sesiones/CSRF, dos organizaciones FICTICIAS
y la base local de tres eventos DEMO. Administradores de ambas organizaciones ven
sólo su agenda; una editora conserva lectura y una cuenta sin verificar tiene guía
al panel de correo y 403 al entrar directamente. El regreso a Mi cuenta funciona.
Ocho vistas, 320/390/768/1440 y dos temas, sin desborde o errores JS; foco visible por
teclado. Los procesos propios se cerraron y los eventos originales se conservaron,
sin agendas publicadas. No hubo proveedor o correo real.

Los resultados de suite/CI se registran en el PR al observar su ejecución. Las
pruebas son exclusivamente locales; no se modifica TEST o producción. Que el enlace
exista no certifica activación comercial, piloto, lector de pantalla, zoom nativo
ni integración desplegada.

Backend local: 427 pruebas SQLite con el módulo apagado en 84,576 s, dieciséis
omitidas; con el wheel privado real instalado y la aplicación encendida, 446 pruebas
en 92,943 s, diecisiete omitidas. El contrato de capacidades se comprueba también con
ese flag activo; los tests de Community no dependen de importar el paquete privado.
Checks, ausencia de drift de migraciones y Ruff correctos. No hay migración nueva.

Frontend: formato, lint, tipos, tres archivos Node y build pasan. El manifiesto de
95 archivos compilados es `5dbd4fc6eb19cf2e0076c3014aaba9ed7e323919e33c2a3d0a340a092e06e99a`.
Se conserva el aviso previo del tamaño de MapLibre; no se modifica el mapa en este PR.

[Resultado del runner con API ficticia](evidence/2026-12-09-institutional-navigation/simulated-navigation.json)
y [recorrido con Django real](evidence/2026-12-09-institutional-navigation/real-navigation.json).
Capturas sólo del panel, sin datos de cuenta:

![Panel de agendas en móvil oscuro](evidence/2026-12-09-institutional-navigation/panel-390-dark.png)

![Panel de agendas en escritorio claro](evidence/2026-12-09-institutional-navigation/panel-1440-light.png)
