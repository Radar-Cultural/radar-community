"""Resolve the optional Vue map entry without changing the server-rendered event page."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings


def event_map_assets(request=None, *, entry_name='src/detailMap.ts'):
    if settings.DEBUG:
        origin = settings.FRONTEND_ORIGIN
        if request is not None:
            # Vite preserves the browser Host while proxying to Django's server port.
            # Use that validated frontend origin when the template is served through Vite.
            host = request.get_host()
            if urlsplit(f'//{host}').port not in (None, int(request.get_port())):
                origin = f'{request.scheme}://{host}'
        return {'script': f'{origin}/{entry_name}', 'styles': []}
    manifest_path = (
        Path(getattr(settings, 'FRONTEND_DIST_DIR', settings.BASE_DIR.parent / 'frontend' / 'dist'))
        / '.vite'
        / 'manifest.json'
    )
    try:
        manifest = json.loads(manifest_path.read_text())
        entry = manifest[entry_name]
        styles = set()
        visited = set()

        def collect(key):
            if key in visited:
                return
            visited.add(key)
            chunk = manifest[key]
            styles.update(chunk.get('css', []))
            for imported in chunk.get('imports', []):
                collect(imported)

        collect(entry_name)
        paths = [entry['file'], *sorted(styles)]
        if any(not path.startswith('assets/') or '..' in Path(path).parts for path in paths):
            return None
        return {'script': f'/{entry["file"]}', 'styles': [f'/{path}' for path in sorted(styles)]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        # The plain event, address and link to /mapa/ stay usable before the frontend build exists.
        return None
