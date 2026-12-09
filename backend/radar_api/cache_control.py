class PublicContentCacheControlMiddleware:
    """Prevent stale public API data after a publication is withdrawn."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        from django.conf import settings

        path = request.path_info
        prefix = settings.BACKEND_PATH_PREFIX
        if prefix and path.startswith(prefix + '/'):
            path = path[len(prefix) :]
        if (
            path.startswith('/api/v1/')
            or path.startswith('/eventos/')
            or path.startswith('/organizaciones/')
            or path.startswith(('/og/organizations/', '/og/events/'))
            or path == '/sitemap.xml'
            or (path.startswith('/sitemap-') and path.endswith('.xml'))
        ):
            response['Cache-Control'] = 'no-store'
        if (
            request.method in {'GET', 'HEAD'}
            and response.status_code == 200
            and path.startswith(
                (
                    '/api/v1/events/',
                    '/api/v1/exports/',
                    '/api/v1/places/',
                    '/api/v1/categories/',
                    '/api/v1/audiences/',
                    '/api/v1/organizations/',
                )
            )
        ):
            base = settings.FRONTEND_ORIGIN.rstrip('/') + prefix
            response['Link'] = (
                f'<{base}/openapi.yaml>; rel="service-desc"; '
                f'type="application/yaml", <{base}/>; rel="describedby"'
            )
            response['X-Robots-Tag'] = 'noindex, follow'
        return response
