#!/usr/bin/env python3
"""Bounded read-only HTTP benchmark of Radar test, including Cloudflare headers."""

import argparse
import json
import math
import statistics
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROUTES = [
    '/backend/api/v1/events/?page_size=20',
    '/backend/api/v1/events/?page_size=5',
    '/backend/api/v1/events/discover/?page_size=12',
    '/backend/api/v1/events/nearby/?lat=45.5&lon=-73.6&radius_km=500&page_size=20',
]


def measure(origin, *, count=40, concurrency=4):
    if origin not in ('https://test.radarcultural.mx', 'http://127.0.0.1:8211'):
        raise ValueError('Only the test domain or test loopback are allowed')
    next_request, lock = [0.0], threading.Lock()

    def one(index):
        with lock:
            delay = max(0.0, next_request[0] - time.monotonic())
            next_request[0] = max(time.monotonic(), next_request[0]) + 0.25
        if delay:
            time.sleep(delay)
        path = ROUTES[index % len(ROUTES)]
        request = Request(
            origin + path,
            headers={
                'User-Agent': 'RadarCulturalBenchmark/1.0 (bounded owner-authorized test)',
                'Accept': 'application/json',
                **(
                    {'Host': 'test.radarcultural.mx', 'X-Forwarded-Proto': 'https'}
                    if origin.startswith('http:')
                    else {}
                ),
            },
        )
        started = time.perf_counter()
        result = {'route': path, 'status': 0, 'count': None, 'cf_ray': None, 'cache': None}
        try:
            with urlopen(request, timeout=20) as response:
                body = response.read(2_000_001)
                result.update(
                    status=response.status,
                    bytes=len(body),
                    cf_ray=response.headers.get('CF-Ray'),
                    cache=response.headers.get('CF-Cache-Status'),
                    cache_control=response.headers.get('Cache-Control'),
                )
                payload = json.loads(body)
                result['count'] = payload.get('count')
                result['valid'] = type(payload.get('count')) is int and isinstance(
                    payload.get('results'), list
                )
        except HTTPError as error:
            result.update(status=error.code, valid=False)
        except (URLError, TimeoutError, ValueError) as error:
            result.update(error=type(error).__name__, valid=False)
        result['milliseconds'] = round((time.perf_counter() - started) * 1000, 3)
        return result

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        samples = list(pool.map(one, range(count)))
    grouped = {}
    for path in ROUTES:
        times = sorted(sample['milliseconds'] for sample in samples if sample['route'] == path)
        grouped[path] = {
            'requests': len(times),
            'p50_ms': round(statistics.median(times), 2),
            'p95_ms': times[math.ceil(len(times) * 0.95) - 1],
            'max_ms': times[-1],
        }
    return {
        'origin': origin,
        'requests': count,
        'max_concurrency': concurrency,
        'rate_ceiling_per_second': 4,
        'seconds': round(time.perf_counter() - started, 3),
        'errors': sum(s['status'] != 200 or not s.get('valid') for s in samples),
        'statuses': dict(Counter(s['status'] for s in samples)),
        'routes': grouped,
        'samples': samples,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--origin', default='https://test.radarcultural.mx')
    parser.add_argument('--count', type=int, default=40)
    args = parser.parse_args()
    if not 4 <= args.count <= 100:
        raise ValueError('Benchmark is bounded to 4..100 requests')
    report = measure(args.origin, count=args.count)
    args.output.write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != 'samples'}))
