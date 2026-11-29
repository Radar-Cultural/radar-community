"""Extract visible admission rows for public-page assertions, without JSON-LD."""

from django.test.html import parse_html


def admission_entries(html):
    def hidden(node):
        attrs = dict(node.attributes)
        return (
            node.name in {'script', 'style', 'template'}
            or 'hidden' in attrs
            or attrs.get('aria-hidden') == 'true'
        )

    def text(node):
        if isinstance(node, str):
            return node
        if hidden(node):
            return ''
        return ' '.join(text(child) for child in node.children)

    def rows(node):
        if isinstance(node, str) or hidden(node):
            return
        attrs = dict(node.attributes)
        if node.name == 'ul' and 'admission-list' in attrs.get('class', '').split():
            for child in node.children:
                if getattr(child, 'name', None) == 'li' and not hidden(child):
                    yield ' '.join(text(child).split())
        else:
            for child in node.children:
                yield from rows(child)

    return list(rows(parse_html(html)))
