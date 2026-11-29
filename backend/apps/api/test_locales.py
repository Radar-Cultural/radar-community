from django.test import TestCase


class NativeLocaleTests(TestCase):
    def test_public_portal_uses_native_catalog_and_preserves_api_identifiers(self):
        for language, expected in [
            ('en', 'One catalog'),
            ('fr', 'Un catalogue'),
            ('pt', 'Um catálogo'),
        ]:
            response = self.client.get('/', HTTP_ACCEPT_LANGUAGE=language)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, expected)
            self.assertContains(response, 'events/discover/')
            self.assertEqual(response.headers['Content-Language'], language)

    def test_language_cookie_and_invalid_language_fallback(self):
        self.client.cookies['django_language'] = 'fr'
        response = self.client.get('/', HTTP_ACCEPT_LANGUAGE='en')
        self.assertContains(response, 'Un catalogue')
        self.client.cookies['django_language'] = 'unknown-language'
        response = self.client.get('/', HTTP_ACCEPT_LANGUAGE='es')
        self.assertContains(response, 'Un catálogo')
