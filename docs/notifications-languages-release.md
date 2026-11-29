# Idiomas, recordatorios y accesibilidad

Entrega solicitada el 29 de noviembre de 2026, issues #55–#60. La activación y las comprobaciones públicas se registran al final, separadas de las pruebas locales.

## Uso

La opción «Aa» de navegación abre idioma y accesibilidad; el menú móvil conserva acceso.
La portada tiene catálogos locales en español, inglés, francés y portugués. La interfaz
no envía contenido a servicios de traducción. Django usa gettext/LocaleMiddleware para
portal, fichas y su administración nativa. Los datos culturales y nombres propios permanecen
en origen; no se inventan traducciones de títulos, reseñas, términos legales ni fuentes.

Las preferencias de accesibilidad permiten texto mayor, contraste, menos movimiento y
enlaces subrayados. Se guardan en el navegador y pueden restablecerse. Dialog nativo,
Escape y retorno de foco; no sustituyen etiquetas semánticas ni ajustes del sistema.

Una persona con cuenta puede guardar eventos desde tarjeta o ficha y elegir anticipación
(sin aviso, al inicio, 15 min, 1 h o 1 día). En Mi cuenta → Tus eventos y recordatorios,
configura idioma, anticipación predeterminada, pausa y dispositivos. «Permitir» pide permiso
al navegador por acción explícita; «Probar» verifica recepción; «Revocar» elimina el endpoint
y las claves. La instalación de PWA ofrece enlace a esta configuración. Los recordatorios
se refieren al inicio de la publicación seleccionada; para una función concreta se guarda
su propia ficha, no se deducen nuevos horarios de una agrupación.

La bandeja es privada. El aviso integral explica favoritos, consentimiento versionado,
proveedores, pantalla bloqueada, retención y revocación. La identidad compartida, asistencia
y Google Calendar continúan fuera de este alcance. No hay copia de identidad desde Luna.

## Entrega y límites

Web Push usa VAPID independiente por instancia y cifra para cada dispositivo. Las claves
privadas quedan fuera de Git y de VITE_*. Worker y timer separados por instancia; cuota,
ledger por aviso/dispositivo, lease, reintentos acotados y eliminación de endpoints 404/410.
Cambios de fecha/estado generan aviso y suprimen recordatorios obsoletos; las retiradas no
exponen contenido. Un fallo tras aceptación del proveedor puede repetir la entrega: el
mismo tag evita acumular copias en el navegador. No existe garantía de recepción con
permisos bloqueados, batería restringida, conexión ausente o navegador incompatible.

Google, Mozilla y Apple son los destinos permitidos, sin redirecciones ni destinos privados.
El endpoint alternativo exacto de Google observado en Chromium está documentado en el
[código oficial](https://chromium.googlesource.com/chromium/src/+/master/testing/variations/);
no se permiten subdominios arbitrarios. En iOS/iPadOS la aplicación debe instalarse en inicio
para usar Web Push. En Brave debe estar disponible su servicio de mensajería push.

## Comprobaciones observadas antes de activar

- Backend local: suite completa inicial de 316 casos, diez omitidos por condiciones de SQLite;
  trece focales finales de notificaciones, incluida sesión real con CSRF y reprogramación.
- Vue: formato, lint, tipos y build; mapa conserva importación diferida. Catálogo de idioma
  separado: el español no descarga otros idiomas; idioma adicional ronda 15–17 KiB gzip.
- Brave: portada 1440×900, 768×1024 y 390×844, ambos temas, texto 125%, contraste/enlaces/movimiento,
  sin errores JS ni desborde; Escape restaura foco. Idiomas de portada y portal comprobados.
- Guardado real: sesión, anticipación 15 min, consulta en cuenta y eliminación; móvil sin desborde.
- Push real aislado: perfil persistente Chromium, suscripción aceptada, envío cifrado al proveedor,
  recepción en service worker mediante `getNotifications`, y revocación. No fue un mock ni
  se reutilizaron claves/cuentas operativas. Incógnito y proveedor bloqueado se probaron como error.
- Social: agentes Facebook/WhatsApp/Twitter reciben HTML e imagen principal PNG HTTP 200. Las fichas
  generan PNG 1200×630 desde WebP local autorizado, sin descarga remota al responder; OG nuevo
  versionado y secure_url. No se afirma controlar la caché de las redes sociales.
- Prioridades: primera imagen visible eager/high, secundarias lazy/async/low, ficha eager/high,
  teselas auto y mapa diferido; se retiró la precarga de una fotografía que la portada no usa.

TEST recibió el mismo lote real: 48 altas y dos Luna enlazados a registros existentes,
258 publicaciones en total; repetición de las 50 sin cambios. Producción conserva sus 50.

## Créditos y publicación

Se mantienen los créditos solicitados para @Abigail0546 (frontend), @lakecg2 (participación
backend) y @netobunobi (testing/DevOps/despliegues), separados de atribuciones de cada imagen.
Los PR modulares son #61 (backend), #62 (interfaz) y #63 (datos, operación y evidencia).
El merge a main requiere revisión o autorización específica de bypass; no se modifica su ruleset.

## Activación observada y evidencia pública

Ambos dominios sirven `20261129-reminders-languages-v4`. El archivo congelado contiene
338 archivos; SHA256 del tar.gz:
`b68286a13e550702786b571e8524f21051e779a6aac76178b7ac5cce72929652`.
El manifiesto SHA256 es
`7107baf8ee89ec36a586b70d9ec0fb378b5a57a88920d209376aad3ad01d32a2`.
La base y los secretos de cada instancia permanecen separados. Las claves privadas VAPID
viven fuera de Git; sólo su clave pública se entrega al navegador. Los dos servicios y
los dos timers específicos de recordatorios se observaron activos.

- Suite PostgreSQL del backend congelado: 319 casos, dos omitidos. Los 211 archivos Python/HTML
  del backend final coinciden con ese candidato; después se completaron catálogos, CSS y frontend.
- Ensayo de migración con filas heredadas: 1.727 filas previas de TEST y 707 de producción
  conservadas, sin cambios ni borrados. Migraciones aditivas aplicadas sin `--fake`.
- Navegador público por dominio: 24 recorridos (portada, mapa, cuenta y ficha × tres tamaños
  × ambos temas) y tres comprobaciones de idioma del portal. Sin errores JavaScript ni
  desborde horizontal, incluso con texto al 125% en ese recorrido.
- Push público real en TEST: registro técnico temporal 201, suscripción aceptada, aviso
  enviado por el timer, recepción observada en el service worker y dispositivo revocado.
  Cuenta técnica, sesiones y claves de dispositivo retiradas después. No se creó cuenta de prueba
  en producción ni se publicaron datos culturales ficticios.
- OG final: 26 pares HTML/imagen entre ambos dominios, solicitados como crawler de Facebook;
  todos HTTP 200 y PNG 1200×630. Esto verifica el origen, no fuerza actualización de caché de Facebook.
- Catálogo final: producción 50/50 publicaciones con imagen; TEST 258 publicaciones, 54 con imagen.
  Importación de las 50 revisiones repetida sin cambios.

La revisión pública detectó una raíz de estáticos antigua en el entorno tras la activación;
se corrigió por instancia y se repitió el recorrido con el CSS final. No se cambiaron DNS,
reglas Cloudflare, protecciones de main ni servicios de otros proyectos.

Evidencia saneada: [resumen](evidence/2026-11-29-engagement/summary.json),
[push TEST](evidence/2026-11-29-engagement/test-public-push.json) y
[metadatos sociales](evidence/2026-11-29-engagement/social-final.json).
Los informes no contienen cuentas, direcciones de atención, endpoints push ni claves.
