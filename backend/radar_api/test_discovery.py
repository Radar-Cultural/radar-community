from django.test import SimpleTestCase, override_settings


@override_settings(FRONTEND_ORIGIN='https://radarcultural.mx')
class DiscoveryMetadataTests(SimpleTestCase):
    def test_platform_graph_and_llms_are_public_read_only_without_database(self):
        graph = self.client.get('/platform.jsonld')
        self.assertEqual(graph.status_code, 200)
        self.assertEqual(graph['Content-Type'], 'application/ld+json')
        self.assertEqual(graph.json()['@graph'][0]['@type'], 'WebSite')
        text = self.client.get('/llms.txt')
        self.assertContains(text, 'OpenAPI')
        self.assertContains(text, 'no autenticación')
        self.assertNotContains(text, 'controller_address')
        self.assertEqual(self.client.post('/llms.txt').status_code, 405)

    def test_robots_allows_public_pages_and_excludes_private_routes(self):
        response = self.client.get('/robots.txt')
        self.assertContains(response, 'Allow: /')
        self.assertContains(response, 'Disallow: /backend/admin/')
        self.assertContains(response, 'Sitemap: https://radarcultural.mx/sitemap.xml')

    @override_settings(FRONTEND_ORIGIN='https://test.radarcultural.mx')
    def test_test_instance_is_not_indexable(self):
        self.assertEqual(self.client.get('/robots.txt').content, b'User-agent: *\nDisallow: /\n')
