#!/usr/bin/env python3
"""Validate/import 100 real events in bounded transactions, collecting SQL timings."""

import argparse
import json
import resource
import sys
import time
from collections import Counter
from pathlib import Path

from import_test_batch import guard_target, import_batch
from publish_test_batch import publish_batch


def run(batch, apply):
    from apps.events.models import Event
    from django.conf import settings
    from django.db import connection

    guard_target(connection.settings_dict['NAME'], settings.FRONTEND_ORIGIN)
    if len(batch.get('events', [])) != 100:
        raise ValueError('This measured run requires exactly 100 reviewed source events')
    timings, commands = [], Counter()

    def timer(execute, sql, params, many, context):
        started = time.perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            timings.append(time.perf_counter() - started)
            commands[sql.lstrip().split(None, 1)[0].upper()] += 1

    report = {
        'applied': apply,
        'events_before': Event.objects.count(),
        'public_before': Event.objects.public().count(),
        'chunks': [],
    }
    started, cpu_started = time.perf_counter(), time.process_time()
    with connection.execute_wrapper(timer):
        for offset in range(0, 100, 20):
            chunk = {'version': 1, 'events': batch['events'][offset : offset + 20]}
            chunk_started = time.perf_counter()
            result = import_batch(chunk, apply=apply)
            report['chunks'].append(
                {
                    'offset': offset,
                    'created': len(result['created']),
                    'skipped': len(result['skipped']),
                    'seconds': round(time.perf_counter() - chunk_started, 4),
                }
            )
        report['import_seconds'] = round(time.perf_counter() - started, 4)
        if apply:
            publication = publish_batch(batch, apply=True)
            report['publication'] = {
                'published': len(publication['published']),
                'already_public': len(publication['already_public']),
                'seconds': publication['seconds'],
            }
    report.update(
        total_seconds=round(time.perf_counter() - started, 4),
        cpu_seconds=round(time.process_time() - cpu_started, 4),
        sql_statements=len(timings),
        sql_seconds=round(sum(timings), 4),
        slowest_sql_ms=round(max(timings, default=0) * 1000, 3),
        sql_commands=dict(commands),
        max_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        events_after=Event.objects.count(),
        public_after=Event.objects.public().count(),
    )
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('batch', type=Path)
    parser.add_argument('--backend', default='/opt/radar-community/current/backend')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    sys.path.insert(0, args.backend)
    import os

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'radar_api.settings')
    import django

    django.setup()
    print(json.dumps(run(json.loads(args.batch.read_text()), args.apply)))
