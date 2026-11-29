import re
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from django.urls import reverse
from django.views.decorators.http import require_safe

from .models import Event


@require_safe
def reviewed_event_image(request, key):
    if not re.fullmatch(r'[a-f0-9]{64}', key):
        raise Http404
    url = settings.FRONTEND_ORIGIN.rstrip('/') + reverse(
        'reviewed-event-image', kwargs={'key': key}
    )
    if not Event.objects.public().filter(image_url=url, include_image_in_open_data=True).exists():
        raise Http404
    path = Path(settings.REVIEWED_IMAGE_CACHE_ROOT) / (key + '.webp')
    try:
        response = FileResponse(path.open('rb'), content_type='image/webp')
    except FileNotFoundError:
        raise Http404 from None
    response['Cache-Control'] = 'no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    return response
