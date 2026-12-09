<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { t } from '../i18n'
import { accountCapabilities, type PublicLegalProfile } from '../api/radar'
import { setPageMeta } from '../api/pageMeta'

const props = defineProps<{ page: 'privacy' | 'terms' | 'conduct' }>()

const titles = {
  privacy: 'Aviso de privacidad',
  terms: 'Términos y condiciones',
  conduct: 'Código de conducta',
}

const legal = ref<PublicLegalProfile | null>(null)
const legalError = ref(false)
const termsVersion = ref('')
const privacyVersion = ref('')
async function loadLegal() {
  legalError.value = false
  try {
    const data = await accountCapabilities()
    legal.value = data.legal || null
    termsVersion.value = data.terms_version || ''
    privacyVersion.value = data.privacy_version || ''
    if (!legal.value) legalError.value = true
  } catch {
    legalError.value = true
  }
}
onMounted(() => {
  setPageMeta(
    titles[props.page],
    `${titles[props.page]} de Radar Cultural.`,
    props.page === 'conduct' ? 'index, follow' : 'noindex, follow',
  )
  if (props.page !== 'conduct') void loadLegal()
})
</script>

<template>
  <article class="information page-width">
    <a href="/">← Volver al inicio</a>
    <p class="information__eyebrow">Radar Cultural · Comunidad</p>
    <h1>{{ titles[page] }}</h1>

    <template v-if="page !== 'conduct'">
      <p class="information__lead">
        {{
          page === 'privacy'
            ? 'Tu información personal no forma parte del catálogo abierto.'
            : 'Descubre y comparte cultura con fuentes, atribución y revisión.'
        }}
      </p>
      <section v-if="legal" aria-labelledby="legal-controller">
        <h2 id="legal-controller">Responsable y contacto</h2>
        <p>{{ legal.controller_name }} es responsable de Radar Cultural Community.</p>
        <p>Domicilio de atención: {{ legal.controller_address }}.</p>
        <p>
          Contacto y solicitudes sobre datos personales:
          <a :href="`mailto:${legal.contact_email}`">{{ legal.contact_email }}</a
          >.
        </p>
        <p>
          Versión: {{ page === 'privacy' ? privacyVersion : termsVersion }}. Vigente desde su
          publicación.
        </p>
      </section>
      <p v-else role="status">
        {{
          legalError
            ? 'No pudimos cargar los datos del responsable. Reintenta antes de crear una cuenta.'
            : 'Cargando los datos del responsable y la versión vigente…'
        }}
        <button v-if="legalError" type="button" @click="loadLegal">Reintentar</button>
      </p>
    </template>
    <template v-if="page === 'privacy'">
      <h2>Qué datos tratamos y para qué</h2>
      <p v-if="page === 'privacy'">
        {{
          t(
            'Los perfiles y agendas de organizaciones son públicos. No muestran correos de contacto, integrantes, permisos o auditoría. La consulta no crea un historial en tu cuenta ni cambia tus gustos o ubicación. Las búsquedas viajan en la URL y pueden aparecer en registros técnicos de acceso.',
          )
        }}
      </p>

      <p>
        Para crear y proteger una cuenta tratamos nombre de usuario, correo electrónico, contraseña
        protegida mediante hash y, si lo eliges, nombre público. Conservamos fecha y versión de la
        aceptación de los documentos de cuenta. El correo y la contraseña no aparecen en la API
        pública.
      </p>
      <p>
        Al aportar eventos se conservan borradores, fuentes, relación con el evento, declaraciones
        de derechos y decisiones editoriales. Las organizaciones usan integrantes y permisos
        propios; una cuenta no recibe acceso a información privada ajena.
      </p>
      <p>
        Las preferencias de descubrimiento son opcionales: categorías, lugares, modalidades e
        idiomas que tú eliges. Puedes modificarlas, desactivarlas o borrarlas desde tu cuenta. No
        inferimos gustos de tu historial ni compartimos cuentas con Luna o Wikimedia. La consulta
        anónima usa descubrimiento aleatorio.
      </p>
      <h2>{{ t('Seguridad del correo y acceso') }}</h2>
      <p>
        {{
          t(
            'Cuando se habilita el correo de seguridad, puedes verificar tu dirección y solicitar recuperación de contraseña. Resend recibe el destinatario y el mensaje con un enlace privado; nunca recibe tu contraseña. Las solicitudes no informan si un correo tiene cuenta. Los desafíos y metadatos se conservan hasta siete días, las cuotas hasta 48 horas y el mensaje cifrado se vacía al resolver, cancelar o caducar. Confirmar una recuperación invalida las sesiones anteriores, pausa notificaciones y revoca dispositivos push; conserva gustos, guardados y membresías. No marca automáticamente el correo como verificado. Las funciones pueden permanecer desactivadas mientras se verifica su operación.',
          )
        }}
      </p>
      <h2>{{ t('Solicitudes de organización') }}</h2>
      <p>
        {{
          t(
            'Las solicitudes de alta o acceso inicial de organizaciones son privadas. Tratamos tu vínculo con la organización, fuentes públicas, declaraciones, versiones del aviso y términos, y huellas de correo y credencial para evitar aprobar un envío tras un cambio de cuenta. La revisión humana separa su respuesta visible de las comprobaciones internas. No envíes documentos de identidad, secretos ni datos sensibles. Los borradores inactivos se eliminan a los 90 días; los envíos caducan a los 90 días y las solicitudes cerradas se anonimizan tras 180 días, sin borrar la organización ni su auditoría de accesos. El estado se consulta en tu cuenta; no se promete correo automático.',
          )
        }}
      </p>
      <h2>{{ t('Invitaciones de equipo') }}</h2>
      <p>
        {{
          t(
            'Los administradores de tu organización pueden invitarte mediante tu correo y consultar el estado de esa invitación. El enlace caduca y exige aceptar con la cuenta destinataria. Si se habilita el envío por correo, Resend recibe el destinatario y el mensaje con nombre de organización, rol, caducidad y enlace para transportarlo. No recibe tu contraseña, gustos ni guardados. Radar cifra el mensaje en cola y elimina ese contenido al terminar o cancelar los intentos; conserva la invitación y auditoría para gestionar los accesos. Un enlace revocado no permite incorporarse al equipo. El envío automático puede no estar disponible; siempre se indica si se ha preparado únicamente un enlace manual.',
          )
        }}
      </p>
      <h2>Eventos guardados y recordatorios opcionales</h2>
      <p>
        Si guardas eventos, Radar conserva de forma privada la relación con tu cuenta y la
        anticipación del recordatorio. Puedes quitar cada guardado. Las notificaciones están
        apagadas inicialmente: sólo se activan cuando lo eliges y das permiso en el navegador.
        Puedes pausarlas, cambiar idioma y anticipación, revocar dispositivos y borrar avisos desde
        tu cuenta.
      </p>
      <p>
        Para Web Push conservamos el endpoint y las claves públicas de cifrado del dispositivo,
        fecha y versión del consentimiento. El envío utiliza el proveedor del navegador (Google,
        Mozilla o Apple), que recibe los datos técnicos necesarios para entregar el mensaje cifrado.
        El título de un evento puede aparecer en la pantalla bloqueada si tu sistema lo permite. No
        usamos este canal para publicidad, no copiamos suscripciones desde Luna y no compartimos tus
        guardados con otras agendas.
      </p>
      <p>
        Los avisos se conservan hasta 90 días y las pruebas hasta un día; revocar un dispositivo
        elimina su endpoint y claves. El permiso del sistema se controla también desde los ajustes
        del navegador. La entrega depende del dispositivo, conexión y proveedor; no es una garantía
        de acceso, cambio de programación ni asistencia.
      </p>
      <h2>Ubicación, cookies y servicios externos</h2>
      <p>
        La ubicación se solicita sólo al pulsar «Usar mi ubicación». En la búsqueda de proximidad
        las coordenadas viajan en la URL de la consulta y pueden aparecer en registros operativos;
        no se guardan como parte de tu perfil. Puedes colocar un punto manual sin conceder
        geolocalización. En la ficha, la distancia local se calcula en tu navegador.
      </p>
      <p>
        La portada prioriza Puebla sin estimar tu ubicación por IP. Si eliges usar tu ubicación, se
        redondea a dos decimales para buscar eventos en un radio de 50 km. No se conserva en tu
        perfil ni en los recorridos temporales de descubrimiento. Estos recorridos guardan
        identificadores y orden de eventos durante 15 minutos, sin coordenadas ni distancias. Puedes
        volver a Puebla o salir de la página para descartar la ubicación de la pantalla.
      </p>
      <p>
        La sesión utiliza cookies necesarias HttpOnly y protección CSRF; el idioma, el tema y las
        preferencias de accesibilidad pueden guardarse en el navegador. No utilizamos estas
        funciones para vender perfiles ni enviar publicidad. Las páginas e imágenes se sirven por
        Cloudflare y el origen administrado para Radar; los mapas consultan teselas de
        OpenStreetMap. Las imágenes externas se solicitan a su fuente. Estos proveedores reciben
        datos técnicos de conexión al prestar sus servicios.
      </p>
      <p>
        Los widgets muestran el catálogo público dentro de otro sitio. No reciben credenciales de tu
        cuenta de Radar. Si nos escribes, el correo se atiende en la cuenta del proyecto y puede ser
        encaminado por Cloudflare hacia Gmail. Los enlaces a sitios ajenos quedan sujetos a sus
        respectivos avisos.
      </p>
      <h2>Conservación y seguridad</h2>
      <p>
        La cuenta y sus preferencias se conservan mientras mantengas la cuenta o sean necesarias
        para atender obligaciones y solicitudes. Los borradores y decisiones editoriales se
        conservan para gestionar aportaciones, derechos y retiradas. Las sesiones tienen caducidad y
        los recorridos de descubrimiento son temporales.
      </p>
      <p>
        Los registros de acceso de Nginx rotan a catorce días y se conservan las catorce copias de
        respaldo locales más recientes. Los respaldos tienen acceso restringido y no se publican. No
        se promete borrado instantáneo de copias de respaldo; las solicitudes se aplican al
        tratamiento activo y se mantienen las restricciones que correspondan durante su rotación.
      </p>
      <p>
        Usamos permisos por objeto, HTTPS, validación, CSRF, límites de solicitudes y contraseñas
        con hash. Ningún sistema ofrece riesgo cero; los incidentes relevantes se comunicarán por
        los canales de contacto disponibles.
      </p>
      <h2>Tus derechos y opciones</h2>
      <p>
        Puedes solicitar acceso, rectificación, cancelación u oposición, limitar usos o revocar el
        consentimiento escribiendo al contacto del responsable. Indica el derecho que deseas ejercer
        y un medio para responder. Sólo se solicitará la información proporcional necesaria para
        verificar tu identidad; nunca envíes contraseñas o tokens.
      </p>
      <p>
        Las solicitudes se atienden por el responsable conforme a los plazos y supuestos legales
        aplicables. Desactivar gustos no elimina tu cuenta; cerrar sesión tampoco. No existe
        actualmente un borrado automático de cuenta desde el panel. Una ficha cultural y la
        atribución que deba conservarse se distinguen de tus datos privados.
      </p>
      <h2>Datos abiertos, edad y cambios del aviso</h2>
      <p>
        El catálogo abierto contiene únicamente eventos aprobados y sus datos culturales
        autorizados. Correos de cuenta, contraseñas, gustos y decisiones privadas no se convierten
        en datos abiertos. No solicitamos datos sensibles ni datos financieros para crear la cuenta.
        El registro está destinado a personas mayores de edad; no publiques datos privados de
        menores.
      </p>
      <p>
        Los cambios se publicarán en esta misma página con su versión. Si cambia una finalidad que
        requiera tu consentimiento, deberá solicitarse de nuevo. Puedes seguir consultando el
        catálogo público sin crear una cuenta.
      </p>
    </template>
    <template v-else-if="page === 'terms'">
      <h2>Servicio y alcance</h2>
      <p>
        Radar Cultural Community permite descubrir actividades culturales reales y aportar
        información para revisión. La consulta y difusión mediante estas funciones son gratuitas.
        Radar no vende entradas ni se convierte en organizador de una actividad por mostrar su
        ficha; confirma horarios, disponibilidad y condiciones con la fuente y el organizador real.
      </p>
      <h2>Cuentas y participación</h2>
      <p>
        El registro está destinado a personas mayores de edad. Debes proporcionar datos veraces y
        proteger tu contraseña. No compartas una cuenta personal para gestionar un equipo: utiliza
        las membresías de organización disponibles. Una cuenta de Radar no crea automáticamente una
        cuenta en Luna o Wikidata.
      </p>
      <p>
        Activar el perfil difusor permite preparar borradores propios o del equipo autorizado y
        enviarlos a revisión. No concede publicación automática ni facultad de modificar eventos
        ajenos. Los administradores de organizaciones gestionan sus integrantes; la verificación y
        publicación corresponden al personal editorial.
      </p>
      <h2>Contenido, derechos y revisión</h2>
      <p>
        Las fichas deben describir eventos reales, identificar fuentes, organizador, fecha y zona
        horaria, lugar o enlace en línea y condiciones de entrada conocidas. Declara como
        desconocido lo que no puedas comprobar. No publiques datos privados de personas ni imágenes
        sin permiso y atribución suficientes.
      </p>
      <p>
        Al enviar una propuesta confirmas su exactitud y tus derechos para aportar cada componente
        conforme a la licencia declarada. Hechos, descripción e imágenes pueden tener condiciones
        distintas. La licencia CC BY 4.0 del código de Radar no cambia la licencia de esos
        contenidos ni de los datos personales.
      </p>
      <p>
        El equipo puede solicitar correcciones, rechazar, publicar o retirar contenido. Las
        cancelaciones y reprogramaciones conservan identidad e historial cuando corresponde. La
        moderación no certifica por sí sola todas las condiciones de un evento. Puedes comunicar
        errores o reclamaciones al contacto del responsable, aportando fuente y contexto sin
        secretos.
      </p>
      <h2>Uso permitido y límites</h2>
      <p>
        Respeta a las personas y el código de conducta. No suplantes identidades, eludas permisos o
        límites, envíes spam, contenido falso o material ilícito, ni intentes acceder a datos
        privados. La API pública es de lectura y paginada; las integraciones requieren sus permisos
        y revisión propios.
      </p>
      <p>
        Las cuentas o integraciones podrán limitarse o suspenderse de forma proporcionada ante abuso
        o incidentes, conservando la información necesaria para atender reclamaciones. Una
        credencial revocada deja de autorizar solicitudes. No se promete disponibilidad
        ininterrumpida ni recuperación automatizada de contraseñas mientras esa función no exista.
      </p>
      <h2>Reutilización, baja y modificaciones</h2>
      <p>
        Los eventos abiertos pueden viajar a otros sitios conforme a sus licencias y atribuciones.
        La retirada en Radar no elimina automáticamente copias que terceros hayan obtenido
        legítimamente. Las solicitudes relativas a la cuenta y los datos personales se atienden
        según el aviso de privacidad.
      </p>
      <p>
        Los cambios de estos términos se publicarán aquí con nueva versión. Los envíos de eventos
        requieren la aceptación vigente que presenta el formulario. La consulta sin cuenta no
        equivale a aceptar publicidad ni finalidades opcionales. Las normas aplicables y los
        derechos irrenunciables de las personas prevalecen sobre estos términos.
      </p>
    </template>

    <template v-else>
      <p class="information__lead">
        Queremos una comunidad cultural abierta, respetuosa e inclusiva.
      </p>
      <h2>Cómo participamos</h2>
      <ul>
        <li>Tratamos a las demás personas con empatía y respeto.</li>
        <li>Recibimos los comentarios constructivos con apertura.</li>
        <li>Asumimos los errores, los corregimos y aprendemos de ellos.</li>
        <li>Priorizamos el bienestar colectivo.</li>
      </ul>
      <h2>Conductas que no aceptamos</h2>
      <ul>
        <li>Acoso, ataques personales, insultos o atención no deseada.</li>
        <li>Lenguaje o imágenes sexualizadas en espacios de colaboración.</li>
        <li>Divulgar información privada sin permiso explícito.</li>
        <li>Otras conductas incompatibles con un entorno profesional y seguro.</li>
      </ul>
      <h2>Alcance y aplicación</h2>
      <p>
        El código se aplica en los espacios del proyecto y a quienes lo representan oficialmente. La
        coordinación puede editar o retirar aportaciones contrarias a estas normas. No publiques
        datos personales o evidencia sensible en issues.
      </p>
      <p>
        El texto completo y su atribución están disponibles en el
        <a
          href="https://github.com/Radar-Cultural/radar-community/blob/main/CODE_OF_CONDUCT.md"
          target="_blank"
          rel="noopener noreferrer"
          >repositorio del proyecto</a
        >.
      </p>
    </template>
  </article>
</template>

<style scoped>
.information {
  min-height: 70vh;
  max-width: 56rem;
  padding-block: calc(var(--header) + 4rem) 7rem;
}
.information > a {
  color: var(--text-soft);
  text-decoration: none;
}
.information__eyebrow {
  margin-top: 4rem;
  color: var(--accent-ink);
  font-size: 0.8rem;
  font-weight: 750;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.information h1 {
  margin: 0.5rem 0 2rem;
  font-family: var(--display);
  font-size: clamp(3rem, 7vw, 6rem);
  line-height: 0.98;
  letter-spacing: -0.06em;
}
.information h2 {
  margin-top: 2.5rem;
  font-family: var(--display);
  font-size: 1.6rem;
}
.information p,
.information li {
  font-size: 1.05rem;
  line-height: 1.75;
}
.information__lead {
  font-size: 1.3rem !important;
  font-weight: 650;
}
.information ul {
  padding-left: 1.5rem;
}
.information li + li {
  margin-top: 0.5rem;
}
.information a {
  color: inherit;
}
</style>
