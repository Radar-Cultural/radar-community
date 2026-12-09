# Radar Cultural · Radar Community

**Un catálogo cultural revisado para descubrir eventos y compartirlos entre agendas.**

Radar Community conecta a las personas con eventos, experiencias y espacios culturales mediante difusión gratuita y datos abiertos con procedencia. Reúne la consulta pública, la aportación de información y la revisión editorial en una plataforma que otras agendas pueden consumir.

[Repositorio público](https://github.com/Radar-Cultural/radar-community) · [Plataforma](https://radarcultural.mx) · [Instancia de pruebas](https://test.radarcultural.mx) · [Contrato OpenAPI](backend/openapi.yaml)

## Explorar la plataforma

1. Consulta la [agenda](https://radarcultural.mx/agenda/), filtra por fecha y ubicación y abre una ficha: sus horarios, fuente, imágenes y condiciones de reutilización se conservan junto al evento. La [instancia de pruebas](https://test.radarcultural.mx) permite evaluar el catálogo ampliado.
2. Explora el [mapa](https://radarcultural.mx/mapa/), coloca un punto o comparte tu ubicación sólo para esa búsqueda. La vista compatible 2D y la vista avanzada permiten consultar la misma información cultural.
3. Crea una cuenta para guardar gustos y eventos. Un perfil difusor puede preparar aportaciones y [solicitar una organización](https://radarcultural.mx/cuenta/#solicitudes-organizacion), siempre con permisos y revisión humana.
4. Configura un [widget](https://radarcultural.mx/widgets/) e integra una agenda pública en otro sitio. Comprueba las mismas fichas mediante [OpenAPI](backend/openapi.yaml), Schema.org y archivos descargables.

La versión activa, sus flags y las verificaciones de TEST y producción están en [estado de operación](docs/production-runtime.md). Un componente disponible en código puede seguir cerrado o pendiente de operación real.

## Qué ofrece Radar Community

El código de `v0.2.0` incluye agenda con filtros, descubrimiento, mapa, fichas públicas y widgets configurables. Una misma publicación revisada alimenta la interfaz, la API JSON y sus representaciones Schema.org JSON-LD, microdatos HTML, RDF/XML e iCalendar.

La portada comienza con Puebla, sin inferir ubicación por IP; puedes elegir cercanía mediante permiso de ubicación o volver a Puebla. En la agenda, la exploración anónima es aleatoria. Una cuenta puede configurar gustos explícitos y privados, modificarlos, desactivarlos o explorar temporalmente al azar. La personalización mantiene espacio para descubrir otros eventos.

La edición distingue al organizador real, la organización publicadora y quien aporta la información. Los borradores personales o de equipo pasan por revisión; los permisos de una organización no conceden publicación automática. Django Admin conserva la decisión editorial sobre publicaciones y retiradas.

| Participante | Función |
| --- | --- |
| Visitante | Consultar y descubrir el catálogo público sin cuenta. |
| Persona con cuenta | Gestionar gustos privados, guardar eventos, configurar recordatorios y preparar aportaciones autorizadas. |
| Difusor o creador | Preparar borradores con fuente, fechas, ubicación y derechos; enviarlos a revisión. |
| Equipo de organización | Colaborar con permisos por objeto y gestionar integrantes e integraciones según su rol. |
| Personal editorial de Radar | Revisar, publicar, corregir y retirar contenido. |

**El registro y la difusión se habilitan por instancia**, con aviso vigente, aceptación explícita y sesión protegida. Cada difusor prepara borradores para revisión; no publica automáticamente. La disponibilidad real se consulta en `/backend/api/v1/auth/capabilities/`. No se publican credenciales de demostración ni datos privados del responsable en Git.

La navegación «Aa» permite elegir español, inglés, francés o portugués y ajustar tamaño de texto, contraste, movimiento y enlaces. Los títulos y descripciones culturales conservan su idioma original. Con cuenta se pueden guardar eventos y configurar recordatorios Web Push en [Mi cuenta](https://radarcultural.mx/cuenta/#notificaciones), con permiso explícito y revocación por dispositivo. En iPhone/iPad se requiere instalar la PWA. Véanse [uso, límites y evidencia de la entrega](docs/notifications-languages-release.md).

Los [perfiles de organizaciones](docs/organization-agenda.md) reúnen su programación pública con filtros por responsable y organización difusora. Su identidad mantiene UUID y enlaces revisados; las membresías y contactos permanecen privados. Desde [Mi cuenta](https://radarcultural.mx/cuenta/#solicitudes-organizacion), una persona difusora puede solicitar alta o acceso inicial mediante fuentes públicas y revisión humana. El trámite no concede publicación automática ni transfiere equipos existentes; [flujo y controles](docs/organization-requests.md).

## Tres métodos de intercambio cultural

| Método | Funcionamiento y evidencia |
| --- | --- |
| Widget | Un sitio incorpora mediante iframe una vista pública de Radar; la información se consulta en origen. Hay configuración de agenda, presentación y filtros, y una alternativa servida por el backend. Véase [widgets](docs/widgets-backend.md). |
| Schema.org en páginas | Las fichas publicadas incluyen JSON-LD y microdatos HTML del mismo evento. El recolector admite HTML estructurado sin ejecutar scripts y conserva procedencia y derechos. |
| Archivos descargables | Radar ofrece páginas JSON-LD acotadas; el exportador de Luna prepara JSON, JSON-LD y NDJSON con identidad estable, revisiones, licencias por campo y recibos de retirada. Véase [recopilación editorial](docs/harvesting.md). |

La entrada sigue el flujo **fuente → validación y derechos → cuarentena o revisión editorial → catálogo aprobado → agendas y widgets**. Importar información no la publica automáticamente. Los errores, páginas incompletas o ausencias no se interpretan como permiso para borrar eventos; las retiradas requieren evidencia explícita y revisión.

**TEST reúne 258 publicaciones**, incluidas 200 importadas de Artsdata, siete de Luna y el lote internacional revisado con imágenes. De sus publicaciones, 54 tienen imagen autorizada. El lote de producción se reprodujo con 48 altas y dos Luna existentes actualizados, conservando sus identificadores; repetirlo no creó duplicados. Se conservaron las fechas originales, incluidos eventos históricos. Las fotografías Artsdata sin licencia acreditada no se reutilizan. No se copiaron cuentas, credenciales ni preferencias. Véanse [integración con Luna](docs/luna-integration.md), [reproducción del lote](ops/event_imports/production-images/README.md) y [verificación de datos abiertos](docs/wikidata-lod-verification.md).

**Producción ya contiene 50 eventos reales con imágenes originales autorizadas**, de
Finlandia (41), Taiwán (6), Francia (1) y México (2). Se optimizaron a WebP con calidad 92;
se conservan fuente, crédito y derechos por fotografía. Esta selección revisada proviene
de Helsinki Linked Events, el Ministerio de Cultura de Taiwán, OpenAgenda y Luna; no se
atribuyen a Artsdata imágenes cuya licencia no está acreditada. Véase la
[verificación de producción](docs/production-images-2026-11-29.md).

La [verificación de Wikidata y datos enlazados](docs/wikidata-lod-verification.md) permite revisar identidades, procedencia y representaciones de un mismo evento. La sede Palais Montcalm tiene una equivalencia editorial verificada con [Wikidata Q3360900](https://www.wikidata.org/wiki/Q3360900) en TEST; no se presenta esa comprobación como verificación de todas las entidades.

El mapa admite clusters y radio geodésico, alternativa 2D para navegadores sin WebGL,
cantidad configurable entre 1 y 100 eventos por página, Ctrl+rueda y punto arrastrable.
Los metadatos [SEO y agentes](docs/seo-and-agents.md) enlazan OpenAPI, sitemap y llms.txt;
la integración MCP permanece propuesta en [#42](https://github.com/Radar-Cultural/radar-community/issues/42).

## Datos abiertos, Schema.org y Wikidata

Schema.org aporta un vocabulario común para fechas, sedes, organizadores, estados y relaciones entre eventos. Wikidata permite enlazar entidades culturales con identificadores compartidos; las equivalencias se revisan antes de publicarse. La implementación no escribe automáticamente en Wikidata.

La procedencia y los derechos se conservan por componente: un dato factual, una descripción y una imagen pueden tener condiciones distintas. Una URL pública no concede por sí misma una licencia. Los registros con derechos o ubicación incompletos pueden permanecer en cuarentena hasta completar su revisión.

El modelo actual cubre agrupaciones y funciones, programas internos sencillos, sedes, zonas IANA verificadas, estados y entradas. Las ampliaciones del perfil complejo —exposiciones, horarios de visita, repertorios y pertenencias múltiples— quedan para la siguiente etapa, en las issues [#25](https://github.com/Radar-Cultural/radar-community/issues/25), [#26](https://github.com/Radar-Cultural/radar-community/issues/26), [#27](https://github.com/Radar-Cultural/radar-community/issues/27), [#28](https://github.com/Radar-Cultural/radar-community/issues/28) y [#29](https://github.com/Radar-Cultural/radar-community/issues/29), y el [perfil documentado](docs/coafina-model-profile.md).

## Arquitectura y calidad

| Capa | Tecnologías |
| --- | --- |
| Interfaz | Vue 3, Vite, TypeScript, MapLibre GL JS, Luxon y pnpm. |
| API y dominio | Python, Django 5.2, Django REST Framework y PostgreSQL. |
| Publicación | Gunicorn, Nginx y Cloudflare Tunnel. |
| Verificación | Pruebas de Django en SQLite y PostgreSQL, contratos OpenAPI/Postman, Ruff, ESLint, comprobación de tipos y build de Vue. |

Las lecturas públicas sólo incluyen publicaciones aprobadas. Las escrituras privadas usan autenticación, permisos por objeto y CSRF para sesiones de navegador. Las listas tienen límites y paginación; las pruebas cubren aislamiento, abuso, concurrencia, derechos y retiradas. Las comprobaciones locales, de servidor y del dominio público se registran por separado.

Radar conserva la autoridad sobre el catálogo y el estado privado implementado. Guardados, recordatorios y notificaciones ya funcionan en Radar; la identidad compartida entre clientes y la asistencia siguen el [inventario de capacidades](docs/radar-api-central-gap.md).

## Ejecutar en desarrollo

Sigue primero la [guía de desarrollo](docs/development.md) para configurar un entorno y una base locales.

Backend:

```bash
cd backend
python -m venv .venv
.venv/bin/python -m pip install --requirement requirements-dev.txt
cp .env.example .env
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

Frontend, en otra terminal:

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm dev
```

Vite usa el proxy de desarrollo hacia Django. En los dominios desplegados, el cliente consulta la API bajo `/backend/`; los secretos de cada instancia permanecen fuera del repositorio. Consulta [despliegue](docs/deployment.md) antes de operar un servidor.

## Documentación del proyecto

- [Contrato OpenAPI](backend/openapi.yaml) y [guía de API](docs/api.md).
- [Recopilación, cuarentena y revisión de fuentes](docs/harvesting.md).
- [Integración y fronteras con Luna](docs/luna-integration.md).
- [Modelo de eventos](docs/architecture-events.md) y [perfil ampliado de la siguiente etapa](docs/coafina-model-profile.md).
- [Arquitectura](docs/architecture.md), [backend](docs/backend.md) y [equipos de organizaciones](docs/organization-teams.md).
- [Desarrollo](docs/development.md), [despliegue](docs/deployment.md) y [estado de operación](docs/production-runtime.md).
- [Presentación vigente y su validación](docs/startup-presentation.md); historia del concurso conservada por separado.
- [Cobertura nativa de idiomas y pendientes](docs/native-language-coverage.md), con alcance por componente.
- [Contribuciones](CONTRIBUTING.md), [seguridad](SECURITY.md) y [contexto para agentes](AGENTS.md).

## Agenda para organizaciones y piloto institucional

Community permite consultar perfiles públicos, gestionar equipos autorizados, proponer eventos para revisión e insertar widgets del catálogo abierto. Las solicitudes no conceden publicación automática y la organización publicadora se distingue del organizador real.

Radar Institutional es una línea separada en desarrollo privado para configuración y operación de agendas institucionales. El módulo privado no es un requisito para consultar Community ni una segunda autoridad de eventos o cuentas. Su instalación, alcance comercial y piloto con organizaciones reales se validarán por separado. No se anuncia un cliente gubernamental contratado ni un servicio institucional completo por tener un widget disponible.

Para preparar un piloto hacen falta una organización y personas autorizadas, fuentes y permisos de imágenes verificables, criterios de aceptación y responsables de revisión y soporte. El correo transaccional real continúa pendiente de activación; el estado de solicitudes se consulta en la cuenta. Véanse [equipos](docs/organization-teams.md) y [solicitudes de organización](docs/organization-requests.md).

## Créditos

| Colaboración | Aportación |
| --- | --- |
| [Abigail Narcizo](https://github.com/Abigail0546) | Todo el frontend. |
| [Carlos Sotelo](https://github.com/lakecg2) | Participación en el backend. |
| [netobunobi](https://github.com/netobunobi) | Testing, DevOps y despliegues. |

La coordinación técnica corresponde a Sergio Rubín. La [historia del proyecto](docs/coafina.md) conserva el contexto inicial, las referencias del concurso y sus evidencias; no sustituye el estado actual.

Las atribuciones de componentes, tipografías y otros recursos de terceros se conservan en sus avisos correspondientes.

## Licencia y atribución

El **código y la documentación propios de Radar Community** se publican bajo **Creative Commons Atribución 4.0 Internacional (CC BY 4.0)**. El texto legal oficial completo está en [LICENSE](LICENSE). Al reutilizarlos, atribuye a Radar Cultural y a sus autores, enlaza el repositorio y la licencia e indica los cambios conforme a sus condiciones.

Las dependencias, componentes adaptados, tipografías, fotografías y otros materiales de terceros conservan sus licencias y atribuciones: consulta los [avisos del frontend](frontend/THIRD_PARTY_NOTICES.md), los [avisos del backend](backend/THIRD_PARTY_NOTICES.md) y los archivos de licencia junto a cada recurso. Los datos de eventos, sus descripciones e imágenes mantienen los permisos declarados por componente; la licencia del código no los relicencia.
