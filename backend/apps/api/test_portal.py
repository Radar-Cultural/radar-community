from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from apps.api.portal import event_graph


class EventGraphTests(SimpleTestCase):
    def test_only_allowlisted_event_metadata_is_exposed(self):
        graph = event_graph()
        fields = {field['name'] for node in graph['nodes'] for field in node['fields']}
        self.assertTrue({'event_kind', 'starts_at', 'parent'} <= fields)
        self.assertFalse({'email', 'password', 'created_by', 'user', 'contact_email'} & fields)
        self.assertEqual(
            {edge['flow'] for edge in graph['edges']},
            {'catalog', 'editorial', 'export', 'identity'},
        )


class PortalTests(TestCase):
    def test_public_portal_schema_and_contract(self):
        for path in ('/', '/esquema/', '/openapi.yaml'):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        response = self.client.get('/esquema/')
        self.assertContains(response, 'event-graph')
        self.assertContains(response, 'Iniciar simulación')
        self.assertContains(response, 'Wikidata')

    def test_content_negotiation_preserves_json_and_read_only_api(self):
        client = APIClient()
        html = client.get('/api/v1/events/', HTTP_ACCEPT='text/html')
        self.assertContains(html, 'Radar Cultural · API')
        self.assertTrue(html['Content-Type'].startswith('text/html'))
        json = client.get('/api/v1/events/', HTTP_ACCEPT='application/json')
        self.assertEqual(json.json()['results'], [])
        self.assertEqual(json['Cache-Control'], 'no-store')
        self.assertEqual(client.get('/api/v1/', HTTP_ACCEPT='text/html').status_code, 200)
        self.assertEqual(client.post('/api/v1/events/', {}).status_code, 405)
