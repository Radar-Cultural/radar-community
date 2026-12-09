# Changelog

Todos los cambios relevantes de Radar Community se documentarán en este archivo.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto utiliza [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Directorio y perfiles públicos de organizaciones verificadas con agenda por papel/periodo, JSON-LD, enlaces de identidad, OG y sitemap; conserva privacidad de integrantes y revisión editorial.

- Preparación de verificación de correo y recuperación con enlaces de un uso, CSRF, cuotas privadas y revocación de sesiones/push al confirmar; envío real cerrado hasta validar proveedor.

- Invitaciones de equipo por enlace privado, consulta paginada y revocación/salida con contribuciones pausadas; transporte opcional cifrado para Resend, desactivado hasta validación operativa.

- Nueva landing con identidad de cartografía cultural, temas claro/oscuro y movimiento accesible.
- Base de Django REST Framework con cuentas, catálogos, lugares, eventos y moderación.
- API pública de sólo lectura versionada y contrato OpenAPI.
- Colección Postman Git-native con aserciones reutilizables del contrato público.
- Pruebas de visibilidad, filtros, validación de eventos y bloqueo de escrituras.
- `AGENTS.md` con contexto seguro para contribuciones asistidas por IA.
- CI y Dependabot para Python, Django y DRF.

### Changed

- Actualiza Django dentro de la rama5.2LTS y las versiones de herramientas frontend cross-spawn/minimatch; conserva el catálogo, contratos y apariencia. Locks, auditorías y compatibilidad se verifican por separado del despliegue.

- El mapa agrupa cantidad, fechas y orden en ajustes con aplicación conjunta; mantiene radio contextual, grupos, paginación y selección accesible. El modo 2D admite gesto horizontal, controles de movimiento y zoom; la ubicación tardía no reemplaza un punto elegido y se respeta el ajuste de movimiento reducido.

- Portada con prioridad para Puebla, gustos explícitos y cercanía opcional sin guardar ubicación en el perfil.
- Carrusel de eventos desplazable por ratón, tacto y teclado, sin duplicados ni movimiento automático.
- Arquitectura y despliegue actualizados de Vercel a Nginx con Cloudflare Tunnel dedicado.
- Documentación y plantillas de contribución ampliadas para frontend, backend, API y migraciones.

## [0.1.0] - 2026-10-30

### Added

- Landing “Próximamente”.
- Diseño responsive e identidad visual inicial.
- Configuración de Vue 3, Vite y TypeScript.
- Metadatos SEO, accesibilidad y soporte para movimiento reducido.
- Configuración inicial del repositorio, colaboración y CI.
- Preparación original para despliegue estático.

[Unreleased]: https://github.com/Radar-Cultural/radar-community/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Radar-Cultural/radar-community/releases/tag/v0.1.0
