# Propuestas nativas de Radar — decisión #22

Radar es la única autoridad de una propuesta creada nativamente. GitHub continúa siendo
autoridad de las issues ya creadas allí: un vínculo editorial opcional no es un mirror,
sincronización ni promesa de implementación. No se crea ninguna issue automáticamente.

Las sesiones de navegador usan CSRF; no hay escritura anónima. Una persona autenticada
crea y edita únicamente sus borradores, revisa su contenido y confirma publicación y código
de conducta antes de enviar. El envío pasa a `submitted`, nunca a público. Sólo una persona
con permiso editorial explícito modera. Los estados son `draft`, `submitted`, `public` y
`withdrawn`. Una retirada deja de responder en lecturas públicas inmediatamente; no vuelve
a publicarse sin un nuevo envío y decisión editorial.

## Contrato a incorporar en OpenAPI antes de los modelos

- `GET /api/v1/proposals/`: lista paginada exclusivamente de propuestas `public`.
- `GET /api/v1/proposals/{id}/`: detalle público; cualquier otro estado devuelve 404.
- `GET/POST /api/v1/me/proposals/`: lista privada paginada y creación de un borrador propio.
- `GET/PATCH/DELETE /api/v1/me/proposals/{id}/`: lectura propia, edición sólo de `draft` y
  descarte lógico. Objetos de otra persona devuelven 404.
- `POST /api/v1/me/proposals/{id}/submit/`: exige booleanos verdaderos
  `confirms_publication` y `confirms_conduct`; registra las versiones de consentimiento.
- `POST /api/v1/me/proposals/{id}/withdraw/`: retira un envío o publicación propios.
- `GET /api/v1/editorial/proposals/` y `GET /api/v1/editorial/proposals/{id}/`:
  revisión privada paginada con permiso `proposals.moderate_proposal`.
- `POST /api/v1/editorial/proposals/{id}/decision/`: `action` es `publish`,
  `return_to_draft` o `withdraw`; `reason` privado obligatorio (10–2000 caracteres).
  `github_issue_url` opcional sólo admite issues del repositorio Radar Community.

Entrada: `kind` (`suggestion` o `proposal`), `title` (1–180 caracteres), `body`
(1–6000 caracteres de texto plano), `links` (hasta cinco URL HTTP(S) públicas distintas).
No se descargan las URL ni se interpreta HTML/Markdown como código. Se rechazan HTML,
esquemas activos, credenciales en URL, destinos locales/privados y caracteres de control.
Las vulnerabilidades y secretos pertenecen al canal privado de SECURITY.md, no a propuestas
públicas. No se solicitan contactos adicionales ni se simulan votos o seguimiento.

Salida pública explícita: `id`, `kind`, `title`, `body`, `links`, `state=public`,
`github_issue_url`, `published_at`, `updated_at`. No incluye personas, correos,
consentimientos, huellas de deduplicación ni auditoría. La salida propia añade
`created_at`, `submitted_at`, `withdrawn_at`; la salida editorial añade auditoría privada.
Todas las respuestas llevan `Cache-Control: no-store`.

## Cuotas, moderación y conservación

Hasta veinte borradores/envíos pendientes por persona y cinco envíos en una ventana móvil
de 24 horas; se serializan mediante bloqueo de la persona. Una huella normalizada por autor
evita duplicados activos, también al competir transacciones. Un throttle adicional limita
peticiones; no sustituye cuotas ni los límites de Nginx/Cloudflare. La edición invalida el
consentimiento anterior; el moderador no puede editar el texto silenciosamente.

Un comando explícito `purge_proposals` elimina borradores sin actividad durante 90 días.
Pasados 180 días de retirada, elimina título/cuerpo/enlaces/consentimiento/huella y vínculo
de autor, y conserva sólo un registro técnico de ID/estados/fechas sin razones ni personas.
Ese registro técnico anónimo queda sólo en Admin; no se sirve como contenido en la API.
No añade un timer en otros despliegues. La cuenta puede retirarse sin hacer público su ID.

`COMMUNITY_PROPOSALS_ENABLED` controla la disponibilidad y se anuncia en capabilities.
Las lecturas propias, retirada y descarte siguen disponibles para una cuenta activa aunque
se cierre la recepción, para no impedir el control y la retirada del contenido ya entregado.
El valor por defecto fuera de desarrollo es falso; la activación pública requiere los datos
legales reales y la decisión del propietario. Este flag no sustituye la implementación,
migraciones, permisos ni las pruebas integradoras. Las migraciones sólo agregan tablas.
