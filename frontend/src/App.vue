<script setup lang="ts">
import { t } from './i18n'
import { defineAsyncComponent, onMounted, onErrorCaptured, ref, type Component } from 'vue'
import PageLoadError from './components/PageLoadError.vue'
import PageLoading from './components/PageLoading.vue'
function page(loader: () => Promise<{ default: Component }>) {
  return defineAsyncComponent({
    loader: async () => (await loader()).default,
    loadingComponent: PageLoading,
    errorComponent: PageLoadError,
    delay: 150,
    timeout: 20000,
  })
}
const pageError = ref(false)
onErrorCaptured(() => {
  pageError.value = true
  return false
})
import SiteFooter from './components/SiteFooter.vue'
import SiteHeader from './components/SiteHeader.vue'
import { initTheme } from './composables/useTheme'
const CollaboratePage = page(() => import('./components/CollaboratePage.vue'))
const AccountPage = page(() => import('./components/AccountPage.vue'))
const AgendaPage = page(() => import('./components/AgendaPage.vue'))
const OrganizationsPage = page(() => import('./components/OrganizationsPage.vue'))
const ContributePage = page(() => import('./components/ContributePage.vue'))
const EmbedWidget = page(() => import('./components/EmbedWidget.vue'))
const EventPage = page(() => import('./components/EventPage.vue'))
const HomePage = page(() => import('./components/HomePage.vue'))
const InformationPage = page(() => import('./components/InformationPage.vue'))
const MapPage = page(() => import('./components/MapPage.vue'))
const WidgetStudio = page(() => import('./components/WidgetStudio.vue'))

const path = window.location.pathname
const isHome = path === '/'
const isCollaborate = path === '/colaborar/'
const isAgenda = path === '/agenda/'
const isMap = path === '/mapa/'
const isOrganizations = path === '/organizaciones/'
const isAccount = path === '/cuenta/'
const isContribute = path === '/publicar/'
const isWidgetStudio = path === '/widgets/'
const isEmbed = path === '/embed/'
const eventSlug = path.match(/^\/eventos\/([^/]+)\/$/)?.[1]
const informationPage =
  path === '/privacidad/'
    ? 'privacy'
    : path === '/terminos/'
      ? 'terms'
      : path === '/codigo-de-conducta/'
        ? 'conduct'
        : null

onMounted(initTheme)
</script>

<template>
  <EmbedWidget v-if="isEmbed" />
  <template v-else>
    <a class="skip-link" href="#contenido">{{ t('Saltar al contenido') }}</a>
    <SiteHeader :home="isHome" />
    <main id="contenido">
      <PageLoadError v-if="pageError" />
      <HomePage v-else-if="isHome" />
      <CollaboratePage v-else-if="isCollaborate" />
      <AgendaPage v-else-if="isAgenda" />
      <MapPage v-else-if="isMap" />
      <OrganizationsPage v-else-if="isOrganizations" />
      <AccountPage v-else-if="isAccount" />
      <ContributePage v-else-if="isContribute" />
      <WidgetStudio v-else-if="isWidgetStudio" />
      <EventPage v-else-if="eventSlug" :slug="eventSlug" />
      <InformationPage v-else-if="informationPage" :page="informationPage" />
      <AgendaPage v-else />
    </main>
    <SiteFooter />
  </template>
</template>
