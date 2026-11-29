# Idiomas, recordatorios y accesibilidad

Entrega solicitada el 29 de noviembre de 2026, issues #55–#60. El despliegue se verifica
por separado; este documento no atribuye a un build local activación pública.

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
Los PR modulares son #61 (backend), #62 (interfaz) y el PR de operación de esta entrega.
El merge a main requiere revisión o autorización específica de bypass; no se modifica su ruleset.
