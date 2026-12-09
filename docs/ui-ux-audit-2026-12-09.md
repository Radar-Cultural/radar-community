# Auditoría visual inicial y movimiento reducido — 9 de diciembre de 2026

Se inició una revisión de Radar con un snapshot público de 50eventos en SQLite aislada.
No se modificaron datos de producción ni se desplegó código. No se da por concluida la
revisión completa de UI/UX. El arreglo de sede JSON-LD (#98/PR99) es independiente.

## Hallazgo corregido en esta rama

La preferencia interna «Reducir movimiento» quitaba la transición CSS pero no detenía el
intervalo de CulturalMorph: la figura del pie saltaba cada 4,2 s. El componente sólo consultaba
prefers-reduced-motion del sistema. Ahora comprueba también data-reduce-motion, escucha
radar-accessibility-change, cancela antes de reactivar y retira listeners al desmontarse.
Sólo cambia CulturalMorph.vue; no hay rediseño, cambios de imágenes, créditos o dependencias.

La prueba del componente en la aplicación real cubre ambas preferencias, varios cambios
sucesivos, una sola progresión al reactivar, desmontaje de Vue y teclado. Matriz 1440×900,
768×1024, 390×844 en ambos temas, con Poppins/Instrument Sans cargadas. Se usa reloj controlado
para medir el intervalo; es evidencia de lógica/estado, junto a capturas inspeccionadas.
Formato, lint y tipos correctos en la copia de revisión. Las ejecuciones del checkout final
y CI se registrarán después de observarlas; no se infieren desde la copia temporal.

Respetar preferencias de movimiento sigue la [guía WAI](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html).
Este informe no certifica cumplimiento WCAG global ni clasifica automáticamente el salto
sin transición como un incumplimiento normativo de ese criterio concreto.

## Cobertura realmente comprobada

- Las 50fichas Django del snapshot respondieron 200, con H1, sin pageerror ni desborde global
  móvil. Es un barrido funcional: no se ejercitó cada enlace o botón de cada ficha.
- Tres fichas representativas (programa compuesto, título chino y curso), agenda y configurador
  de widgets, en tres tamaños y dos temas: 30 casos. Se inspeccionaron capturas representativas;
  no se denomina revisión visual profunda de los 50 registros.
- Agenda responde a Enter en «Explorar al azar» con aria-pressed=true. Widget cambia de Lista
  a Tarjetas y produce layout=grid. Menú/preferencias responden a Escape y devuelven foco.
- Los primeros 40 pasos de Tab por tres pantallas móviles no detectaron foco con centro tapado
  o sin outline/sombra mediante la comprobación automática. No demuestra contraste ni reemplaza
  lector de pantalla o revisión visual de cada foco.
- Las fuentes respondieron 200. Se corrigió la ruta temporal de dependencias y se repitió la
  matriz tras cargarlas; las capturas anteriores a esa corrección no validan tipografía.

Las imágenes externas se bloquearon deliberadamente durante el recorrido local. Sus fallos
no se registran como defecto del producto y su disponibilidad no está validada por este informe.
No se automatizaron cuentas ni servicios de terceros.

## Checklist de continuidad, no completada por la muestra

- [ ] Revisar cada control/estado en portada, agenda, mapa y fichas: hover, foco, carga, error,
  vacío y recuperación; asociar cada hallazgo a una reproducción y archivo.
- [ ] Auditar programa/funciones y sus sedes tras el arreglo #98, sin confundir recinto y sala.
- [ ] Cubrir cuenta autenticada, organizaciones, invitaciones, aportaciones y flujos destructivos
  con fixtures privados locales; no crear personas o aprobaciones ficticias en vivo.
- [ ] Medir contraste, tamaño de objetivos,320 px, 200% zoom y reflujo; probar lectores de pantalla.
- [ ] Probar Brave real, mapa/WebGL/2D, geolocalización denegada y fallos de red.
- [ ] Revisar imágenes desde orígenes autorizados y widget incrustado en otro origen.
- [ ] Validar idiomas y nombres culturales originales en los estados anteriores (#92).
- [ ] Probar con personas ajenas al equipo antes de afirmar navegación intuitiva universal.

Fuentes de evidencia en `evidence/2026-12-09-ui-audit/`: barrido, muestra, fuentes, acciones,
foco y corrección de movimiento. No se presentan estos datos como métricas de satisfacción,
ventas o disponibilidad de toda la plataforma.
