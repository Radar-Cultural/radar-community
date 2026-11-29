"""Bounded local documents. This module deliberately has no network client."""

import hashlib
import json
import os
import stat
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from django.core.exceptions import ValidationError

MAX_BYTES = 2 * 1024 * 1024
MAX_ITEMS = 100
MAX_DEPTH = 32
MAX_NODES = 10_000
FORMATS = {'jsonld', 'microdata', 'luna-v1'}
EVENT_TYPES = {
    'Event',
    'EventSeries',
    'Festival',
    'PerformingArtsEvent',
    'TheaterEvent',
    'MusicEvent',
    'DanceEvent',
    'VisualArtsEvent',
    'LiteraryEvent',
    'ScreeningEvent',
    'EducationEvent',
    'ExhibitionEvent',
    'ComedyEvent',
    'SocialEvent',
    'ChildrensEvent',
}


def digest(value):
    content = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(content.encode()).hexdigest()


def read_local_file(path):
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
                raise ValidationError('Usa un archivo regular de hasta 2 MiB.')
            content = stream.read(MAX_BYTES + 1)
    except OSError as error:
        raise ValidationError('No se pudo leer un archivo local regular sin symlinks.') from error
    if len(content) > MAX_BYTES:
        raise ValidationError('El documento supera 2 MiB.')
    try:
        return content.decode('utf-8-sig'), hashlib.sha256(content).hexdigest()
    except UnicodeDecodeError as error:
        raise ValidationError('El archivo debe ser UTF-8.') from error


def _pairs(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValidationError('El JSON contiene claves repetidas.')
        output[key] = value
    return output


def bounded_json(content):
    if len(content.encode()) > MAX_BYTES:
        raise ValidationError('El documento supera 2 MiB.')
    try:
        value = json.loads(
            content,
            object_pairs_hook=_pairs,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError('constant')),
        )
    except (ValueError, RecursionError) as error:
        raise ValidationError('JSON inválido o excesivamente anidado.') from error
    stack = [(value, 0)]
    nodes = 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        if depth > MAX_DEPTH or nodes > 30_000:
            raise ValidationError('El JSON supera los límites de estructura.')
        if isinstance(item, dict):
            stack.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            stack.extend((child, depth + 1) for child in item)
    return value


def schema_type(value):
    values = value if isinstance(value, list) else [value]
    for item in values:
        if isinstance(item, str):
            term = item.removeprefix('https://schema.org/').removeprefix('http://schema.org/')
            if term in EVENT_TYPES:
                return term
    return ''


def _append(node, name, value):
    if name in node:
        if not isinstance(node[name], list):
            node[name] = [node[name]]
        node[name].append(value)
    else:
        node[name] = value


class MicrodataParser(HTMLParser):
    """A deliberately small, local-only microdata profile; no JS or itemref expansion."""

    VOID = {
        'area',
        'base',
        'br',
        'col',
        'embed',
        'hr',
        'img',
        'input',
        'link',
        'meta',
        'param',
        'source',
        'track',
        'wbr',
    }

    def __init__(self, base_url):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.stack = []
        self.roots = []
        self.nodes = 0
        self.extracted_bytes = 0

    def charge(self, size):
        self.extracted_bytes += size
        if self.extracted_bytes > MAX_BYTES:
            raise ValidationError('El microdata excede el presupuesto global de datos extraídos.')

    def handle_starttag(self, tag, attrs):
        self.nodes += 1
        if self.nodes > MAX_NODES or len(self.stack) >= MAX_DEPTH:
            raise ValidationError('El HTML supera los límites de estructura.')
        if len(attrs) != len({key for key, _value in attrs}):
            raise ValidationError('El perfil microdata no admite atributos repetidos.')
        attrs = dict(attrs)
        if 'itemref' in attrs:
            raise ValidationError('El perfil local no admite itemref.')
        ignored = tag in {'script', 'style', 'iframe', 'object'} or any(
            item['ignored'] for item in self.stack
        )
        owner = next(
            (item['node'] for item in reversed(self.stack) if item['node'] is not None), None
        )
        node = None
        properties = (attrs.get('itemprop') or '').split()
        if len(properties) > 1 or any(len(name) > 80 for name in properties):
            raise ValidationError(
                'El perfil local admite una propiedad de hasta ochenta caracteres por elemento.'
            )
        self.charge(sum(len(name.encode()) + 4 for name in properties))
        if not ignored and 'itemscope' in attrs:
            types = (attrs.get('itemtype') or '').split()
            if not types or any(
                not kind.startswith(('https://schema.org/', 'http://schema.org/')) for kind in types
            ):
                raise ValidationError('Usa tipos Schema.org explícitos en microdata.')
            self.charge(sum(len(value.encode()) for value in types) + 20)
            node = {'@type': types[0].rsplit('/', 1)[-1]}
            if attrs.get('itemid'):
                node['@id'] = urljoin(self.base_url, attrs['itemid'])
                self.charge(len(node['@id'].encode()) + 10)
            if owner is not None and properties:
                for name in properties:
                    _append(owner, name, node)
            elif schema_type(node['@type']):
                self.roots.append(node)
        value = attrs.get('content')
        if value is None:
            value = attrs.get('datetime')
        if value is None and tag in {'a', 'area', 'link'}:
            value = attrs.get('href')
        if value is None and tag in {'img', 'audio', 'video', 'source'}:
            value = attrs.get('src')
        if value and tag in {'a', 'area', 'link', 'img', 'audio', 'video', 'source'}:
            value = urljoin(self.base_url, value)
        if properties and value is not None:
            self.charge(len(value.encode()) + 2)
        frame = {
            'tag': tag,
            'node': node,
            'owner': owner,
            'properties': properties,
            'value': value,
            'text': [],
            'ignored': ignored,
        }
        self.stack.append(frame)
        if tag in self.VOID:
            self._finish()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if not self.stack or self.stack[-1]['tag'] != tag:
            raise ValidationError('El perfil microdata requiere etiquetas balanceadas.')
        self._finish()

    def _finish(self):
        frame = self.stack.pop()
        if frame['node'] is None and not frame['ignored'] and frame['owner'] is not None:
            value = frame['value']
            if value is None:
                value = ''.join(frame['text']).strip()
            for name in frame['properties']:
                typed = value
                if name == 'isAccessibleForFree' and value in {'true', 'false'}:
                    typed = value == 'true'
                _append(frame['owner'], name, typed)

    def handle_data(self, data):
        if any(frame['ignored'] for frame in self.stack):
            return
        for frame in self.stack:
            if frame['properties'] and frame['node'] is None and frame['value'] is None:
                self.charge(len(data.encode()) + 2)
                frame['text'].append(data)


def parse_microdata(content, base_url):
    if len(content.encode()) > MAX_BYTES:
        raise ValidationError('El documento supera 2 MiB.')
    parser = MicrodataParser(base_url)
    try:
        parser.feed(content)
        parser.close()
    except (ValueError, RecursionError) as error:
        raise ValidationError('HTML microdata inválido.') from error
    if parser.stack:
        raise ValidationError('El perfil microdata requiere etiquetas balanceadas.')
    return parser.roots


def _validate_contexts(value):
    if isinstance(value, dict):
        context = value.get('@context')
        if context is not None:
            contexts = context if isinstance(context, list) else [context]
            for item in contexts:
                if isinstance(item, str) and item.rstrip('/') in {
                    'https://schema.org',
                    'http://schema.org',
                }:
                    continue
                if isinstance(item, dict) and set(item) <= {'@vocab', 'hydra', 'schema'}:
                    schema_urls = {
                        'https://schema.org',
                        'http://schema.org',
                        'https://schema.org/',
                        'http://schema.org/',
                    }
                    if (
                        item.get('@vocab', 'https://schema.org/') in schema_urls
                        and item.get('schema', 'https://schema.org/') in schema_urls
                        and item.get('hydra', 'http://www.w3.org/ns/hydra/core#')
                        in {'http://www.w3.org/ns/hydra/core#', 'https://www.w3.org/ns/hydra/core#'}
                    ):
                        continue
                raise ValidationError(
                    'El perfil local no admite contextos remotos ni redefinir propiedades.'
                )
        for key, child in value.items():
            if key != '@context':
                _validate_contexts(child)
    elif isinstance(value, list):
        for child in value:
            _validate_contexts(child)


def _jsonld_nodes(value):
    if isinstance(value, dict) and value.get('@type') == 'DataFeed':
        elements = value.get('dataFeedElement', [])
        if not isinstance(elements, list) or len(elements) > MAX_ITEMS:
            raise ValidationError('El DataFeed excede cien elementos.')
        value = [entry.get('item') for entry in elements if isinstance(entry, dict)]
    if isinstance(value, dict) and '@graph' in value:
        value = value['@graph']
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        raise ValidationError('Usa un evento o un @graph/lista de eventos.')

    def check_identifiers(item):
        if isinstance(item, dict):
            if '@id' in item and not isinstance(item['@id'], str):
                raise ValidationError('Los identificadores JSON-LD deben ser texto.')
            for child in item.values():
                check_identifiers(child)
        elif isinstance(item, list):
            for child in item:
                check_identifiers(child)

    check_identifiers(value)
    index = {}
    for node in value:
        if not isinstance(node, dict) or not node.get('@id'):
            continue
        key = node['@id']
        if key in index and digest(index[key]) != digest(node):
            raise ValidationError('El grafo repite un identificador con contenido diferente.')
        index[key] = node

    # Bound expansion as well as input: a tiny shared DAG can otherwise expand exponentially.
    expansion_steps = 0
    expansion_bytes = 0
    expansion_references = 0

    # Resolve local references only. Never download @context, @id or subEvent.
    def resolve(node, seen, depth=0, resolve_refs=True):
        nonlocal expansion_steps, expansion_bytes, expansion_references
        expansion_steps += 1
        if isinstance(node, dict):
            expansion_bytes += 2 + sum(len(json.dumps(key).encode()) + 2 for key in node)
        elif isinstance(node, list):
            expansion_bytes += 2 + len(node)
        else:
            expansion_bytes += len(json.dumps(node, ensure_ascii=False).encode())
        if expansion_bytes > MAX_BYTES:
            raise ValidationError('El grafo excede el presupuesto de bytes expandidos.')
        if expansion_steps > 30_000:
            raise ValidationError('El grafo excede el presupuesto de expansión local.')
        if depth > MAX_DEPTH:
            raise ValidationError('El grafo excede la profundidad permitida.')
        if isinstance(node, dict):
            if resolve_refs and set(node) == {'@id'} and node['@id'] in index:
                if node['@id'] in seen:
                    raise ValidationError('El grafo local contiene referencias cíclicas.')
                expansion_references += 1
                if expansion_references > 1000:
                    raise ValidationError('El grafo excede mil referencias resueltas.')
                return resolve(index[node['@id']], seen | {node['@id']}, depth + 1)
            return {
                key: resolve(
                    child,
                    seen | {node.get('@id', '')},
                    depth + 1,
                    resolve_refs=resolve_refs and key not in {'superEvent', '@context'},
                )
                for key, child in node.items()
            }
        if isinstance(node, list):
            return [resolve(child, seen, depth + 1, resolve_refs=resolve_refs) for child in node]
        return node

    return [
        resolve(node, {node.get('@id', '')})
        for node in value
        if isinstance(node, dict) and schema_type(node.get('@type'))
    ]


def document_items(content, format, source):
    if format == 'microdata':
        roots = parse_microdata(content, source.base_url)
    else:
        value = bounded_json(content)
        _validate_contexts(value)
        if format == 'luna-v1':
            if (
                not isinstance(value, dict)
                or type(value.get('version')) is not int
                or value.get('version') != 1
            ):
                raise ValidationError('Se requiere una envoltura Luna versión 1.')
            if (
                type(value.get('snapshot_revision')) is not int
                or not 0 <= value['snapshot_revision'] <= 9_223_372_036_854_775_807
            ):
                raise ValidationError('snapshot_revision debe ser un entero positivo acotado.')
            origin = value.get('source')
            if (
                not isinstance(origin, dict)
                or origin.get('id') != 'luna'
                or not isinstance(origin.get('url'), str)
                or (urlsplit(origin['url']).scheme, urlsplit(origin['url']).netloc)
                != (urlsplit(source.base_url).scheme, urlsplit(source.base_url).netloc)
            ):
                raise ValidationError('El origen del archivo Luna no corresponde a la fuente.')
            if value.get('next') and not isinstance(value['next'], str):
                raise ValidationError('next debe ser una URL de texto o null.')
            if value.get('next'):
                next_url = urlsplit(value['next'])
                base = urlsplit(source.base_url)
                if (next_url.scheme, next_url.netloc) != (base.scheme, base.netloc):
                    raise ValidationError('La página siguiente debe pertenecer al mismo origen.')
            items = value.get('items')
            if not isinstance(items, list) or len(items) > MAX_ITEMS:
                raise ValidationError('Usa hasta cien recibos por archivo.')
            if any(not isinstance(item, dict) for item in items):
                raise ValidationError('Cada recibo debe ser un objeto.')
            return items
        if isinstance(value, dict):
            view = value.get('hydra:view', {})
            next_url = view.get('hydra:next') if isinstance(view, dict) else None
            if next_url and not isinstance(next_url, str):
                raise ValidationError('hydra:next debe ser una URL de texto.')
            if next_url:
                parsed, base = urlsplit(next_url), urlsplit(source.base_url)
                if (parsed.scheme, parsed.netloc) != (base.scheme, base.netloc):
                    raise ValidationError('La página siguiente debe pertenecer al mismo origen.')
        roots = _jsonld_nodes(value)
    output, parent_ids, seen_nodes = [], {}, {}
    output_bytes = 0
    for root in roots:
        if schema_type(root.get('@type')) not in {'EventSeries', 'Festival'}:
            continue
        children = root.get('subEvent', [])
        children = [children] if isinstance(children, dict) else children
        if isinstance(children, list):
            for child in children:
                if isinstance(child, dict) and isinstance(child.get('@id'), str):
                    identifier = child['@id']
                    if identifier in parent_ids and parent_ids[identifier] != root.get('@id'):
                        raise ValidationError('Una función no puede pertenecer a dos agrupaciones.')
                    parent_ids[identifier] = root.get('@id')

    def flatten(node, parent=''):
        nonlocal output_bytes
        item = dict(node)
        parent = parent or parent_ids.get(node.get('@id'), '')
        if parent and not item.get('superEvent'):
            item['superEvent'] = {'@id': parent}
        key = item.get('@id')
        if key:
            node_hash = digest(item)
            if key in seen_nodes:
                if seen_nodes[key] != node_hash:
                    raise ValidationError('El archivo repite un evento con contenido diferente.')
                return
            seen_nodes[key] = node_hash
        if len(output) >= MAX_ITEMS:
            raise ValidationError('Usa hasta cien eventos por archivo.')
        output_bytes += len(json.dumps(item, ensure_ascii=False).encode()) + 40
        if output_bytes > MAX_BYTES:
            raise ValidationError('Los eventos extraídos exceden el presupuesto global de bytes.')
        output.append({'event': item, 'status': 'published'})
        children = node.get('subEvent', [])
        if isinstance(children, dict):
            children = [children]
        if not isinstance(children, list):
            raise ValidationError('subEvent debe ser un objeto o una lista.')
        for child in children:
            if schema_type(node.get('@type')) not in {'EventSeries', 'Festival'}:
                break
            if (
                isinstance(child, dict)
                and schema_type(child.get('@type'))
                and child.get('startDate')
            ):
                flatten(child, node.get('@id', ''))

    for node in roots:
        flatten(node)
    if not output and not (
        format == 'jsonld'
        and isinstance(value, dict)
        and value.get('@type') == 'DataFeed'
        and value.get('dataFeedElement') == []
    ):
        raise ValidationError('El archivo no contiene eventos Schema.org reconocibles.')
    return output
