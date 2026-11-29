#!/usr/bin/env python3
"""Snapshot bounded public Artsdata facts; never copy promotional text or images."""

import argparse
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SCHEMA = 'http://schema.org/'
PREFIX = 'PREFIX s: <http://schema.org/>\n'
FIELDS = (
    'name',
    'startDate',
    'endDate',
    'url',
    'location',
    'organizer',
    'offers',
    'isAccessibleForFree',
    'eventStatus',
    'eventAttendanceMode',
    'additionalType',
    'address',
    'geo',
    'streetAddress',
    'addressLocality',
    'addressRegion',
    'addressCountry',
    'postalCode',
    'latitude',
    'longitude',
    'price',
    'priceCurrency',
    'availability',
    'license',
)
PREDICATES = [SCHEMA + field for field in FIELDS] + ['http://dbpedia.org/ontology/timeZone']


def query(text, destination):
    if (
        destination.is_file()
        and destination.with_suffix('.rq').is_file()
        and destination.with_suffix('.rq').read_text() == text
    ):
        rows = json.loads(destination.read_text())['results']['bindings']
        print(destination.name, len(rows), 'cached', flush=True)
        return rows
    request = Request(
        'https://query.artsdata.ca/query?' + urlencode({'query': text}),
        headers={
            'Accept': 'application/sparql-results+json',
            'User-Agent': 'RadarCultural/0.2 (https://test.radarcultural.mx; reviewed test import)',
        },
    )
    started = time.perf_counter()
    with urlopen(request, timeout=45) as response:
        data = response.read(8_000_001)
    if len(data) > 8_000_000:
        raise ValueError('Artsdata response exceeds bounded snapshot size')
    payload = json.loads(data)
    destination.write_bytes(data)
    destination.with_suffix('.rq').write_text(text)
    print(
        destination.name,
        len(payload['results']['bindings']),
        round(time.perf_counter() - started, 3),
        flush=True,
    )
    return payload['results']['bindings']


def facts(identifiers, directory, label):
    rows = []
    predicates = ','.join('<' + p + '>' for p in PREDICATES)
    for offset in range(0, len(identifiers), 25):
        ids = identifiers[offset : offset + 25]
        if any(
            not x.startswith('http://kg.artsdata.ca/resource/') or any(c in x for c in '<>" ')
            for x in ids
        ):
            raise ValueError('Unexpected Artsdata identifier')
        values = ' '.join('<' + x + '>' for x in ids)
        text = (
            PREFIX
            + f"""SELECT DISTINCT ?s ?p ?o WHERE {{
 VALUES ?s {{ {values} }}
 {{ ?s ?p ?o. FILTER(?p IN ({predicates})) }}
 UNION {{ ?s s:address ?address. ?address ?p ?o. FILTER(?p IN ({predicates})) }}
 UNION {{ ?s s:geo ?geo. ?geo ?p ?o. FILTER(?p IN ({predicates})) }}
}} LIMIT 20000"""
        )
        rows += query(text, directory / f'{label}-{offset // 25:02}.json')
        time.sleep(0.1)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('candidates', type=Path)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    candidates = json.loads(args.candidates.read_text())['results']['bindings']
    identifiers = sorted({row['event']['value'] for row in candidates})
    if len(identifiers) > 350:
        raise ValueError('Candidate batch exceeds 350')
    events = facts(identifiers, args.directory, 'events')
    related = sorted(
        {
            row['o']['value']
            for row in events
            if row['p']['value'] in (SCHEMA + 'location', SCHEMA + 'organizer', SCHEMA + 'offers')
            and row['o']['type'] == 'uri'
            and row['o']['value'].startswith('http://kg.artsdata.ca/resource/')
        }
    )
    related_rows = facts(related, args.directory, 'related')
    (args.directory / 'facts.json').write_text(
        json.dumps(events + related_rows, ensure_ascii=False)
    )
