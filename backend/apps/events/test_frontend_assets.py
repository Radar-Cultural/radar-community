import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import RequestFactory, SimpleTestCase, override_settings

from apps.events.frontend_assets import event_map_assets


class EventMapAssetsTests(SimpleTestCase):
    @override_settings(DEBUG=True, FRONTEND_ORIGIN='http://localhost:5174')
    def test_development_uses_configured_vite_origin(self):
        self.assertEqual(event_map_assets()['script'], 'http://localhost:5174/src/detailMap.ts')

    @override_settings(
        DEBUG=True, FRONTEND_ORIGIN='http://localhost:5173', ALLOWED_HOSTS=['testserver']
    )
    def test_vite_proxy_uses_the_validated_browser_host(self):
        request = RequestFactory().get('/', HTTP_HOST='testserver:5174', SERVER_PORT='8000')
        self.assertEqual(
            event_map_assets(request)['script'], 'http://testserver:5174/src/detailMap.ts'
        )

    @override_settings(DEBUG=False)
    def test_missing_build_keeps_plain_html_fallback(self):
        with TemporaryDirectory() as directory, override_settings(FRONTEND_DIST_DIR=directory):
            self.assertIsNone(event_map_assets())

    @override_settings(DEBUG=False)
    def test_production_resolves_css_dependencies_and_rejects_parent_paths(self):
        with TemporaryDirectory() as directory, override_settings(FRONTEND_DIST_DIR=directory):
            manifest = Path(directory) / '.vite' / 'manifest.json'
            manifest.parent.mkdir()
            data = {
                'src/detailMap.ts': {
                    'file': 'assets/event-map-abcd.js',
                    'css': ['assets/event-map-abcd.css'],
                    'imports': ['_map.js'],
                },
                '_map.js': {'file': 'assets/map.js', 'css': ['assets/map.css']},
            }
            manifest.write_text(json.dumps(data))
            result = event_map_assets()
            self.assertEqual(result['script'], '/assets/event-map-abcd.js')
            self.assertIn('/assets/map.css', result['styles'])
            data['src/detailMap.ts']['file'] = 'assets/../../outside.js'
            manifest.write_text(json.dumps(data))
            self.assertIsNone(event_map_assets())

    @override_settings(DEBUG=False)
    def test_invalid_manifest_keeps_plain_html_fallback(self):
        with TemporaryDirectory() as directory, override_settings(FRONTEND_DIST_DIR=directory):
            manifest = Path(directory) / '.vite' / 'manifest.json'
            manifest.parent.mkdir()
            manifest.write_text('{')
            self.assertIsNone(event_map_assets())
