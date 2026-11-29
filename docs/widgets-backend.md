# Widgets públicos del backend (#14)

`GET /api/v1/widgets/config/` valida filtros y devuelve configuración versión 1,
URL de vista previa y HTML del iframe. `GET /api/v1/widgets/preview/` sirve la agenda
con Django Templates, sin JavaScript ni autenticación. Bajo los dominios públicos
ambas rutas incluyen `/backend`. El generador `/widgets/` de Django permite búsqueda,
filtros, selección por títulos, vista previa y código para insertar sin modificar Vue.

| Parámetro | Límite |
| --- | --- |
| `limit` | 1–12 eventos, 6 por defecto |
| `days` | 1–90 días, 30 por defecto |
| `q` | 120 caracteres |
| `category` | Slug ASCII, 180 caracteres |
| `place` | UUID de sede |
| `attendance_mode` | Presencial, virtual o híbrido según los valores OpenAPI |
| `layout` | `list` o `grid` |
| `theme` | `auto`, `light` o `dark` |
| `images` | Booleano; desactivadas por defecto |
| `event_ids` | Hasta 12 UUID distintos separados por comas; conserva el orden elegido |

Sólo se muestran funciones públicas futuras o en curso, con todos sus ancestros públicos.
Se excluyen canceladas y aplazadas. No hay escrituras, cuentas ni perfiles de visitantes.
Los parámetros desconocidos se rechazan; tampoco se acepta CSS, HTML o scripts del cliente.
El generador Vue `/widgets/` también ofrece mapa y personalización acotada; usa `/embed/`
con JavaScript propio y la lectura pública paginada. `event_ids` permite seleccionar hasta doce
UUID en `GET /events/`, siempre dentro del queryset público. No es un filtro por `created_by`.
La selección propia se consulta con sesión en el generador y sólo exporta los IDs elegidos;
ningún iframe obtiene borradores ni credenciales. La selección por organización es dinámica;
una selección por IDs debe actualizarse para incorporar nuevas publicaciones. El generador Django aplica los filtros
del API y enumera hasta 50 funciones para seleccionar, 80 categorías y 100 lugares activos;
la búsqueda permite acotar el catálogo sin mostrar identificadores internos. Sus horarios
se muestran en la zona del evento. La selección se revalida contra publicación, ancestros,
estado y ventana en cada carga; incluir un UUID privado no revela su existencia.

Cada ficha enlaza su URL canónica en Radar y muestra la fuente y el organizador/publicadora
verificados cuando corresponda. Activar imágenes sólo muestra las reutilizables que ya
admite el catálogo, con créditos y licencia. La carga de una imagen externa comunica
la conexión al servidor de esa imagen; no se activa por defecto ni se envían preferencias.
El texto editorial se escapa como HTML. La lista y enlaces funcionan con teclado,
con foco visible y sin depender de animaciones.

La respuesta lleva `Cache-Control: no-store`. Al retirar una ficha o un ancestro desaparece
en la próxima carga; una pestaña ya abierta no recibe actualizaciones en tiempo real.
El consumidor debe recargar periódicamente y respetar las retiradas; no debe crear una
copia pública permanente. El máximo de doce fichas evita una agenda incrustable ilimitada.
Los límites generales de API y los del proxy siguen aplicándose.

Sólo la vista previa permite marcos: elimina su `X-Frame-Options` y declara
`frame-ancestors *` para la distribución pública solicitada. La política CSP bloquea scripts,
formularios y conexiones programadas; el iframe generado usa sandbox y `no-referrer`.
El resto de Django conserva `X-Frame-Options: DENY`. El proxy debe permitir esa excepción
para esta ruta exacta sin extenderla a Admin, sesión ni formularios privados.


El componente Vue incrustado permite scripts propios y mismo origen para consultar la API
pública, y abre enlaces en una pestaña nueva. No recibe permisos de ubicación, cámara o micrófono,
no hace operaciones privadas y usa `credentials: omit` para sus lecturas. Su configuración
se limita a enumeraciones y filtros, sin aceptar HTML, CSS o JavaScript del cliente. La versión
Django sigue disponible como alternativa sin scripts con una política de marcos más restrictiva.

La integración bidireccional está definida en [#21](https://github.com/Radar-Cultural/radar-community/issues/21).
Aún no existen credenciales de clientes ni recepción automática de eventos; el panel indica ese
estado y mantiene la revisión como requisito previo a publicar.
