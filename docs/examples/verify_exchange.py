"""Use the actual Radar parser/normalizer, denying every database SQL operation."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

repository = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repository / 'backend'))
os.environ['DJANGO_SETTINGS_MODULE'] = 'radar_api.settings'
os.environ['DEBUG'] = 'True'
os.environ['SECRET_KEY'] = 'demonstration-only-not-a-live-secret'
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
import django
django.setup()
from django.db import connection
from apps.harvesting.documents import document_items, read_local_file
from apps.harvesting.normalization import normalize
root = Path(__file__).resolve().parent / 'partner-site'
metadata = json.loads((root / 'dataset-metadata.json').read_text())
source = SimpleNamespace(base_url='https://test.radarcultural.mx', time_zone=metadata['time_zone'], rights=metadata['rights'])

def forbid_sql(execute, sql, params, many, context):
    raise AssertionError('This extraction demonstration must never execute SQL')

with connection.execute_wrapper(forbid_sql):
    content, sha256 = read_local_file(root / 'index.html')
    items = document_items(content, 'microdata', source)
    normalized = [normalize(item, source) for item in items]
    jsonld_content, jsonld_sha256 = read_local_file(root / 'event.jsonld')
    jsonld_items = document_items(jsonld_content, 'jsonld', source)
    jsonld_normalized = [normalize(item, source) for item in jsonld_items]
    assert len(jsonld_normalized) == 1
    assert not jsonld_normalized[0]['errors'], jsonld_normalized[0]['errors']
    assert len(normalized) == 1
    result = normalized[0]
    assert not result['errors'], result['errors']
    assert result['payload']['event']['title'] == 'Celebrating Celine - A New Day'
    assert result['payload']['place']['country_code'] == 'CA'
    assert result['payload']['event']['admission_options'][0]['price_currency'] == 'CAD'
    assert result['payload']['event']['time_zone'] == 'America/Montreal'
    assert jsonld_normalized[0]['external_id'] == result['external_id']
    assert jsonld_normalized[0]['payload']['event'] == result['payload']['event']
    assert jsonld_normalized[0]['payload']['place'] == result['payload']['place']
report = {'ok': True, 'database_sql_executed': False, 'source_file': str(root / 'index.html'),
          'sha256': sha256, 'items': len(items), 'title': result['payload']['event']['title'],
          'external_id': result['external_id'], 'errors': result['errors'],
          'warnings': result['warnings'], 'action': result['action'],
          'jsonld_file_sha256': jsonld_sha256, 'jsonld_items': len(jsonld_items),
          'jsonld_errors': jsonld_normalized[0]['errors'], 'jsonld_warnings': jsonld_normalized[0]['warnings'],
          'same_identity_event_and_place_across_methods': True,
          'note': 'Parsing and normalization only; no Source/Run/Revision/Event was created or published.'}

print(json.dumps(report,ensure_ascii=False))
