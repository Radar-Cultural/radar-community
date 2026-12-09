from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.accounts.public_organizations import verified_organizations
from apps.events.models import Event


class StaticSitemap(Sitemap):
    protocol = 'https'

    def items(self):
        return (
            '/',
            '/agenda/',
            '/mapa/',
            '/organizaciones/',
            '/colaborar/',
            '/widgets/',
            '/publicar/',
            '/codigo-de-conducta/',
        )

    def location(self, item):
        return item


class EventSitemap(Sitemap):
    protocol = 'https'
    limit = 10_000

    def items(self):
        return Event.objects.public().only('slug', 'updated_at').order_by('id')

    def location(self, event):
        return reverse('public-event-page', kwargs={'slug': event.slug})

    def lastmod(self, event):
        return event.updated_at


class OrganizationSitemap(Sitemap):
    protocol = 'https'
    limit = 10_000

    def items(self):
        return verified_organizations().only('slug', 'updated_at').order_by('id')

    def location(self, organization):
        return reverse('public-organization-page', kwargs={'slug': organization.slug})

    def lastmod(self, organization):
        return organization.updated_at


sitemaps = {'static': StaticSitemap, 'events': EventSitemap, 'organizations': OrganizationSitemap}
