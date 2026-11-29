#!/usr/bin/env python3
"""Prepare a reviewable test batch from source graphs served by Artsdata."""

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

from fetch_artsdata_facts import query

PREFIX = """PREFIX s: <http://schema.org/>
PREFIX dbo: <http://dbpedia.org/ontology/>
"""


def iri(value):
    if not value.startswith(('http://', 'https://')) or any(c in value for c in '<>"\r\n\t '):
        raise ValueError('Unsafe source identifier')
    return '<' + value + '>'


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value).casefold() if c.isalnum())


def choose(rows, field, default=''):
    values = [row[field] for row in rows if field in row]
    values.sort(
        key=lambda value: (
            {'en': 0, 'fr': 1, 'es': 2}.get(value.get('xml:lang'), 3),
            value['value'],
        )
    )
    return values[0]['value'].strip() if values else default


def prepare(candidates, directory):
    directory.mkdir(parents=True, exist_ok=True)
    zone_rows = query(
        PREFIX
        + """SELECT DISTINCT ?place ?city ?country ?zone WHERE {
      ?place dbo:timeZone ?zone; s:address ?address.
      ?address s:addressLocality ?city; s:addressCountry ?country.
    } LIMIT 10000""",
        directory / 'zones.json',
    )
    zones = defaultdict(set)
    zone_sources = defaultdict(set)
    for row in zone_rows:
        key = (normalized(row['city']['value']), row['country']['value'].upper())
        zones[key].add(row['zone']['value'])
        zone_sources[key].add(row['place']['value'])
    pairs = sorted({(row['g']['value'], row['event']['value']) for row in candidates})
    source_rows = []
    for offset in range(0, len(pairs), 20):
        values = ' '.join(
            '(' + iri(graph) + ' ' + iri(event) + ')'
            for graph, event in pairs[offset : offset + 20]
        )
        text = (
            PREFIX
            + f"""SELECT DISTINCT ?g ?event ?name ?start ?end ?url ?place ?placeName
          ?street ?city ?region ?country ?postal ?lat ?lon ?organizer ?organizerName
          ?free ?price ?currency ?offerUrl ?type ?status ?mode WHERE {{
          VALUES (?g ?event) {{ {values} }}
          GRAPH ?g {{
            ?event s:name ?name; s:startDate ?start; s:url ?url;
              s:location ?place; s:organizer ?organizer.
            ?place s:name ?placeName; s:address ?address.
            ?address s:streetAddress ?street; s:addressLocality ?city; s:addressCountry ?country.
            ?organizer s:name ?organizerName.
            OPTIONAL {{ ?event s:endDate ?end }}
            OPTIONAL {{ ?event s:eventStatus ?status }}
            OPTIONAL {{ ?event s:eventAttendanceMode ?mode }}
            OPTIONAL {{ ?event s:additionalType ?type }}
            OPTIONAL {{ ?event s:isAccessibleForFree ?free }}
            OPTIONAL {{ ?address s:addressRegion ?region }}
            OPTIONAL {{ ?address s:postalCode ?postal }}
            OPTIONAL {{ ?place (s:geo/s:latitude|s:latitude) ?lat }}
            OPTIONAL {{ ?place (s:geo/s:longitude|s:longitude) ?lon }}
            OPTIONAL {{ ?event s:offers ?offer.
              OPTIONAL {{ ?offer (s:price|s:lowPrice) ?price }}
              OPTIONAL {{ ?offer s:priceCurrency ?currency }}
              OPTIONAL {{ ?offer s:url ?offerUrl }}
            }}
          }}
        }} LIMIT 10000"""
        )
        source_rows += query(text, directory / f'source-{offset // 20:02}.json')
    grouped = defaultdict(list)
    for row in source_rows:
        grouped[(row['g']['value'], row['event']['value'])].append(row)
    accepted, rejected = [], Counter()
    seen = set()
    old_sources = {
        row['source_url']
        for row in json.loads(Path('ops/event_imports/batches/2026-11-29.json').read_text())[
            'events'
        ]
    }
    for (graph, event), rows in sorted(
        grouped.items(), key=lambda item: (choose(item[1], 'start'), item[0])
    ):
        try:
            start = datetime.fromisoformat(choose(rows, 'start'))
            if start.tzinfo is None or start <= datetime.now(UTC):
                raise ValueError('nonfuture_or_naive_date')
            # Reject ambiguous function times and venues rather than silently choose one.
            if (
                len({r['start']['value'] for r in rows}) != 1
                or len({r['place']['value'] for r in rows}) != 1
            ):
                raise ValueError('ambiguous_function')
            city, country = choose(rows, 'city'), choose(rows, 'country').upper()
            country = {'CANADA': 'CA'}.get(country, country)
            if not re.fullmatch('[A-Z]{2}', country):
                raise ValueError('invalid_country')
            key = (normalized(city), country)
            if len(zones[key]) != 1:
                raise ValueError('unknown_or_ambiguous_city_timezone')
            zone = next(iter(zones[key]))
            if start.astimezone(ZoneInfo(zone)).utcoffset() != start.utcoffset():
                raise ValueError('timezone_offset_mismatch')
            end_text = choose(rows, 'end')
            if end_text and (
                datetime.fromisoformat(end_text).tzinfo is None
                or datetime.fromisoformat(end_text) <= start
            ):
                raise ValueError('invalid_end')
            status = choose(rows, 'status', 'http://schema.org/EventScheduled').rsplit('/', 1)[-1]
            mode = choose(rows, 'mode', 'http://schema.org/OfflineEventAttendanceMode').rsplit(
                '/', 1
            )[-1]
            if status != 'EventScheduled' or mode != 'OfflineEventAttendanceMode':
                raise ValueError('non_scheduled_or_nonphysical')
            url = choose(rows, 'url')
            iri(url)
            if url in old_sources:
                raise ValueError('already_in_initial_batch')
            identity = (
                normalized(choose(rows, 'name')),
                start.astimezone(UTC).isoformat(),
                normalized(choose(rows, 'street')),
                normalized(city),
                country,
            )
            if identity in seen:
                raise ValueError('duplicate_source_function')
            free_values = {r['free']['value'].lower() for r in rows if 'free' in r}
            prices = set()
            for row in rows:
                if 'price' in row and 'currency' in row:
                    try:
                        price = Decimal(row['price']['value'])
                    except InvalidOperation:
                        continue
                    currency = row['currency']['value'].upper()
                    if price.is_finite() and price > 0 and re.fullmatch('[A-Z]{3}', currency):
                        prices.add((price, currency))
            is_free = 'true' in free_values or '1' in free_values
            if is_free and prices:
                raise ValueError('contradictory_admission')
            if not is_free and not prices:
                raise ValueError('unknown_admission')
            admission = (
                []
                if is_free
                else [
                    {
                        'name': 'Tarifa publicada en la fuente; confirmar cargos y disponibilidad',
                        'price': str(price),
                        'price_currency': currency,
                        'url': url,
                    }
                    for price, currency in sorted(prices)
                ][:8]
            )
            place = {
                'external_id': choose(rows, 'place'),
                'name': choose(rows, 'placeName'),
                'address': choose(rows, 'street'),
                'locality': city,
                'region': choose(rows, 'region'),
                'country_code': country,
                'postal_code': choose(rows, 'postal'),
            }
            lat, lon = choose(rows, 'lat'), choose(rows, 'lon')
            if lat and lon:
                lat, lon = Decimal(lat), Decimal(lon)
                if (
                    not lat.is_finite()
                    or not lon.is_finite()
                    or not (-90 <= lat <= 90 and -180 <= lon <= 180)
                ):
                    raise ValueError('invalid_coordinates')
                place.update(
                    latitude=str(lat.quantize(Decimal('.000001'))),
                    longitude=str(lon.quantize(Decimal('.000001'))),
                )
            title, organizer = choose(rows, 'name'), choose(rows, 'organizerName')
            if not title or not organizer:
                raise ValueError('missing_name_or_organizer')
            types = {r['type']['value'].rsplit('/', 1)[-1] for r in rows if 'type' in r}
            category_map = {
                'MusicEvent': 'Música',
                'MusicPerformance': 'Música',
                'ClassicalMusicPerformance': 'Música',
                'TheaterEvent': 'Teatro',
                'DanceEvent': 'Danza',
                'ComedyEvent': 'Comedia',
                'VisualArtsEvent': 'Artes visuales',
                'WorkshopEvent': 'Talleres',
            }
            category = next(
                (category_map[t] for t in sorted(types) if t in category_map), 'Eventos culturales'
            )
            accepted.append(
                {
                    'external_id': event,
                    'provider': 'Artsdata — grafo fuente ' + graph,
                    'title': title,
                    'summary': f'{title}. Función anunciada en {place["name"]}, {city}.'[:500],
                    'description': (
                        f'Evento anunciado por {organizer} en {place["name"]}, {city}, '
                        'según los datos estructurados del grafo fuente de Artsdata. '
                    )
                    + (
                        'La fuente declara entrada gratuita. '
                        if is_free
                        else 'La fuente publica las tarifas indicadas; confirmar impuestos, '
                        'cargos y disponibilidad. '
                    )
                    + (
                        'Resumen editorial original basado en hechos estructurados; '
                        'consultar la página fuente antes de asistir.'
                    ),
                    'starts_at': start.isoformat(),
                    'ends_at': end_text or None,
                    'time_zone': zone,
                    'language_code': '',
                    'organizer_name': organizer,
                    'category': category,
                    'source_url': url,
                    'admission_type': 'free' if is_free else 'paid',
                    'admission_options': admission,
                    'place': place,
                    'accessibility': (
                        'La fuente estructurada consultada no detalla las condiciones específicas; '
                        'confirmar con la sede.'
                    ),
                    'links': [
                        {'label': 'Página fuente del evento', 'url': url},
                        {'label': 'Datos de procedencia: Artsdata', 'url': graph},
                        {
                            'label': 'Condiciones de procedencia y reutilización',
                            'url': 'https://kg.artsdata.ca/doc/contributor-conditions',
                        },
                    ],
                    'review_notes': [
                        'No se copiaron imágenes ni textos promocionales.',
                        'Zona IANA tomada de sedes Artsdata en la misma ciudad y país, '
                        'comprobada contra el offset del inicio.',
                        'No se crean equivalencias Wikidata.',
                    ],
                    'timezone_evidence': sorted(zone_sources[key]),
                    'source_graph': graph,
                }
            )
            seen.add(identity)
        except (ValueError, InvalidOperation) as error:
            rejected[str(error)] += 1
    # Select across cities first, then fill with remaining distinct functions.
    selected, cities = [], set()
    for row in accepted:
        city = row['place']['locality']
        if city not in cities:
            selected.append(row)
            cities.add(city)
    identifiers = {row['external_id'] for row in selected}
    selected += [row for row in accepted if row['external_id'] not in identifiers]
    selected = selected[:100]
    report = {
        'source_candidates': len(pairs),
        'accepted': len(accepted),
        'selected': len(selected),
        'rejected': dict(rejected),
        'cities': sorted({row['place']['locality'] for row in selected}),
        'with_coordinates': sum('latitude' in row['place'] for row in selected),
    }
    (directory / 'selection-report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2)
    )
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if len(selected) != 100:
        raise ValueError('Fewer than 100 validated source events; batch not finalized')
    batch = {
        'version': 1,
        'target': 'test.radarcultural.mx only',
        'reviewed_at': datetime.now(UTC).date().isoformat(),
        'events': selected,
    }
    (directory / 'batch-100.json').write_text(json.dumps(batch, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('candidates', type=Path)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    prepare(json.loads(args.candidates.read_text())['results']['bindings'], args.directory)
