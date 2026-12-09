# Cobertura nativa de idiomas: inventario y aportaciones

La issue #92 conserva la auditoría completa de rutas, formularios, atributos accesibles,
mensajes y errores. El bloque #95 conecta CommunityComposer, NativeProposalBoard y los
botones de ConfirmAction a los catálogos locales ES/EN/FR/PT. No utiliza traducción de red,
no cambia HTTP, permisos, contratos o estados de la API y no abre el canal de producción.

## Cambio y límites

Ochenta mensajes nuevos en tres catálogos; se reutilizan otros ya existentes. Incluye
preparación, edición, revisión previa, copia, canal cerrado, consentimientos, confirmaciones,
avisos y errores propios de estos componentes. Las fechas públicas siguen el idioma activo.
Los encabezados generados por Radar se traducen; título, texto, alternativas y enlaces
aportados por la persona permanecen originales. Los identificadores kind/state y los
parámetros de GitHub conservan su significado. Guardar no publica ni envía a GitHub.

El componente compartido de confirmación traduce Cancelar y Guardando; sus títulos y acciones
los proporciona cada pantalla. Esto no certifica los demás consumidores ni convierte los
errores crudos del backend o los mensajes dinámicos del cliente HTTP en cobertura completa.
Esos módulos siguen en #92; no se cambia la conducta de errores para ocultar esa brecha.

## Inventario provisional

Se recorrieron las plantillas Vue con el parser del compilador de la versión instalada.
Se detectan texto, atributos y expresiones con literales; nombres de marca, valores originales
y literales técnicos pueden ser falsos positivos. Los 591 candidatos iniciales no son 591
mensajes faltantes confirmados. Tras este bloque quedan 526 candidatos en 25 componentes.
Los tres componentes modificados no tienen candidatos residuales en ese barrido. El footer
ya usa t y todos sus literales tienen catálogo; no necesitó una edición por inferencia.
Falta clasificar scripts, estados compuestos y los once templates Django y módulos de error.
No se marca terminado el inventario de #92 por este primer barrido.

| Componente | Candidatos restantes | Estado |
| --- | --- | --- |
| AccountPage | 5 | Pendiente de revisión semántica y estados |
| AgendaPage | 60 | Pendiente de revisión semántica y estados |
| BrandMark | 2 | Pendiente de revisión semántica y estados |
| CollaboratePage | 2 | Pendiente de revisión semántica y estados |
| ContributePage | 89 | Pendiente de revisión semántica y estados |
| CulturalMap | 1 | Pendiente de revisión semántica y estados |
| EmbedWidget | 15 | Pendiente de revisión semántica y estados |
| EventCardStack | 6 | Pendiente de revisión semántica y estados |
| EventLocationMap | 7 | Pendiente de revisión semántica y estados |
| EventPage | 79 | Pendiente de revisión semántica y estados |
| EventSaveControl | 1 | Pendiente de revisión semántica y estados |
| EventTile | 4 | Pendiente de revisión semántica y estados |
| HomeHero | 1 | Pendiente de revisión semántica y estados |
| InformationPage | 65 | Pendiente de revisión semántica y estados |
| MapFallback | 2 | Pendiente de revisión semántica y estados |
| MapPage | 3 | Pendiente de revisión semántica y estados |
| NotificationPanel | 1 | Pendiente de revisión semántica y estados |
| OrganizationRequestPanel | 1 | Pendiente de revisión semántica y estados |
| OrganizationsPage | 1 | Pendiente de revisión semántica y estados |
| PageLoading | 1 | Pendiente de revisión semántica y estados |
| PreferencePanel | 14 | Pendiente de revisión semántica y estados |
| RouteStory | 1 | Pendiente de revisión semántica y estados |
| SiteConnectionPanel | 62 | Pendiente de revisión semántica y estados |
| ValueScenes | 5 | Pendiente de revisión semántica y estados |
| WidgetStudio | 98 | Pendiente de revisión semántica y estados |

La evidencia JSON incluye método y límites. Las próximas entregas deben tomar rutas o flujos
completos, conservar datos originales y verificar sus estados encendidos/apagados. No basta
con agregar archivos de traducción o escoger idioma.

## Verificación

416 pruebas SQLite en 76,584 s, 16 omisiones; Ruff/check/sin migraciones nuevas. Frontend:
instalación fijada, formato, lint, tipos, nueve pruebas Node en tres archivos y build correctos;
aviso previo de tamaño MapLibre conservado. Tras ajustar el consentimiento se repitieron
formato/lint/tipos/build y su matriz del compilado.

24 casos de formulario (cuatro idiomas, tres tamaños, dos temas) y cuatro flujos locales
reales de crear/editar/consentir/enviar/retirar/descartar con sesión y CSRF. El contenido
original se conserva; el descarte sigue siendo lógico. Escape devuelve foco. La repetición
rápida alcanzó dos 429 en lecturas públicas: las mutaciones recargan esas listas sin credenciales
y comparten el límite anónimo 30/min. Los flujos privados pasaron y la interfaz mostró su
error controlado; no se informa esa prueba como libre de todo error HTTP.

Cuatro recorridos adicionales comprueban, en cada idioma, fallo/recuperación públicos,
enlace largo, copia denegada y fallo de guardado previo a escritura con reintento 201. Esos
fallos se simulan sólo en la red del navegador local, rotulados como tales. GitHub se
reproduce desde campos públicos registrados; no se crean issues externas ni se declara
disponibilidad real del proveedor por ello.

La inspección visual detectó el enlace del consentimiento separado en otra columna al
traducir la frase. Un span mantiene la lectura natural, sin cambiar el consentimiento ni
sus permisos. Matriz final compilada: 24 casos de modal y 24 con canal realmente apagado,
sin desbordes, errores JS/HTTP inesperados ni consultas al canal público cerrado. Lectura
privada y descarte 204 siguen disponibles en los cuatro idiomas. Capturas de formulario y
diálogo francés móvil/portugués tableta inspeccionadas.

Sólo SQLite aislada con tres seed DEMO y cuentas/aportaciones FICTICIAS. No se publican
eventos ficticios ni se envían mensajes externos. CI, ARM y operación se describen en el cierre siguiente. Evidencia: `evidence/2026-12-08-native-contributions/`.

El objetivo general mantiene módulo institucional, perfil ampliado de eventos complejos,
piloto humano, fuentes autorizadas de Puebla, correo y continuidad. #95 no cierra #92.

## Integración y candidato

PR #96, fuente `f22a4806709b594584a63597c7194d56b08d355a`, integrado por squash como main
`c652bce5ce53de6ee0bc4a8c7d5ff41d165f1313`. CI del [PR48231504111](https://github.com/Radar-Cultural/radar-community/actions/runs/48231504111) y [main48231753285](https://github.com/Radar-Cultural/radar-community/actions/runs/48231753285) observados correctos,
workflow `.github/workflows/ci.yml`, SHA y ambos jobs. Backend/frontend coinciden con main.
En Raspberry/Python 3.13/PostgreSQL 17 aislado: 416 pruebas, 96,443 s, dos omisiones.

Candidato `20261208-native-i18n-f22a480`, 363 archivos, SHA256
`a007b8c6048a1be4c1f999e79e6022245ef766337c263d0cf8a1f7b7909f7eb8`;
manifiesto `8ee3cae12dba367147c554947f1bd8bc0aab2b075f88686c1e58f17ee5916300`.
CI de main verificado antes de activar TEST; producción activada después, con respaldo
fresco por instancia. Operador sin migraciones: sólo STATIC_ROOT cambiado; nueve flags,
versión del aviso y demás líneas privadas conservados. No hubo migraciones o importaciones.
258 eventos TEST y 50 de producción; rol de validación sin CREATEDB. Timers de retención de
solicitudes enabled/active, sin modificar sus unidades. Nginx, Cloudflare y otros despliegues
intactos; R2 aplazado y cron operativo conserva su pausa.

Nueve casos públicos por dominio: seis tamaños/temas en español y móvil oscuro EN/FR/PT.
Etiquetas de ambos formularios, alternativas y canal cerrado correctos, sin desbordes,
errores JS/HTTP inesperados, escrituras o consultas al canal público deshabilitado. API 200,
Cloudflare/DYNAMIC y TEST/noindex observados. Capturas con campo visible, después de
estabilizar el desplazamiento, inspeccionadas. GitHub real no se reproduce ni su disponibilidad
se certifica por este recorrido. Las mutaciones privadas positivas permanecen demostradas
sólo en el entorno aislado, sin cuentas ficticias o autoaprobaciones en vivo.

Limpieza local: seis aportaciones FICTICIAS restantes retiradas, cero activas y servidores
propios 8022/5194/5196 cerrados. No se operó sobre 8000/5173 del propietario. #95 completada;
#92 continúa abierta para los demás componentes y errores. Estas lecturas no demuestran
correo, push, aprobaciones humanas, carga masiva o restauración de respaldos.
