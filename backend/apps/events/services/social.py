"""Original social artwork. Render bounded public text, never fetch remote media."""

import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe
from PIL import Image, ImageDraw, ImageFont, ImageOps

from apps.events.models import Event

SECTIONS = {
    'inicio': ('Radar Cultural', 'La cultura está en todas partes'),
    'agenda': ('Agenda', 'Encuentra tu próximo encuentro cultural'),
    'mapa': ('Mapa', 'Explora la cultura por ubicación'),
    'widgets': ('Widgets', 'Una agenda cultural en tu sitio'),
    'colaborar': ('Colaborar', 'Una agenda, muchas manos'),
    'cuenta': ('Cuenta', 'Participa en Radar Cultural'),
    'publicar': ('Compartir', 'Comparte un evento cultural'),
    'embed': ('Widget', 'Eventos culturales publicados'),
    'privacidad': ('Privacidad', 'Aviso de privacidad'),
    'terminos': ('Términos', 'Condiciones de uso'),
    'codigo-de-conducta': ('Comunidad', 'Código de conducta'),
    'datos': ('Datos abiertos', 'Conecta tu proyecto con el catálogo cultural'),
    'esquema': ('Esquema', 'Cómo se conectan los datos culturales'),
    'organizaciones': ('Organizaciones', 'La cultura conecta a quienes la hacen posible'),
}


@lru_cache(maxsize=64)
def social_png(label, title, detail='', demo=False, dark=False):
    canvas, ink, muted = (
        ('#0b0a0f', '#f7f5f0', '#cbc5ce') if dark else ('#faf8f5', '#121116', '#504b55')
    )
    image = Image.new('RGB', (1200, 630), canvas)
    draw = ImageDraw.Draw(image)
    font_path = (
        Path(settings.BASE_DIR) / 'apps/events/static/events/fonts/poppins-latin-600-normal.woff2'
    )

    def font(size):
        return ImageFont.truetype(str(font_path), size)

    # Shared brand geometry; decorative artwork stays away from the text column.
    draw.arc((65, 48, 113, 96), 0, 270, fill=ink, width=10)
    draw.rounded_rectangle((104, 46, 123, 65), radius=4, fill='#ff5a4f')
    draw.ellipse((103, 85, 115, 97), fill='#ea580c')
    draw.text((143, 49), 'Radar Cultural', font=font(27), fill=ink)
    draw.text((68, 158), str(label)[:60], font=font(23), fill=muted)
    text = ' '.join(str(title).split())[:300]
    lines = []
    for size in (60, 54, 48):
        selected = font(size)
        lines = ['']
        for word in text.split():
            # Break a single oversized token to keep it within the image.
            for char in [' ' + word] if draw.textlength(word, font=selected) <= 760 else list(word):
                candidate = (lines[-1] + char).lstrip()
                if draw.textlength(candidate, font=selected) > 760 and lines[-1]:
                    lines.append(char.lstrip())
                else:
                    lines[-1] = candidate
        if len(lines) <= 3:
            break
    if len(lines) > 3:
        lines = lines[:3]
        while draw.textlength(lines[-1] + '…', font=selected) > 760:
            lines[-1] = lines[-1][:-1]
        lines[-1] += '…'
    for index, line in enumerate(lines):
        draw.text((64, 220 + index * (size + 13)), line, font=selected, fill=ink)
    if detail:
        value = str(detail)[:100]
        while draw.textlength(value, font=font(20)) > 760:
            value = value[:-2]
        draw.text((68, 505), value, font=font(20), fill=muted)
    draw.line((68, 567, 1132, 567), fill=muted, width=1)
    draw.text(
        (68, 586),
        'DEMO · Datos de prueba' if demo else 'radarcultural.mx',
        font=font(17),
        fill=muted,
    )
    draw.pieslice((930, 180, 1130, 380), 180, 270, fill='#ff5a4f')
    draw.rounded_rectangle((1042, 292, 1135, 470), radius=10, fill='#6b1536')
    draw.ellipse((931, 402, 1005, 476), fill='#ea580c')
    output = BytesIO()
    image.save(output, 'PNG', optimize=True)
    return output.getvalue()


@lru_cache(maxsize=8)
def entry_png(section, dark=False):
    """Original schematic map, not fabricated event pins or a fetched tile map."""
    canvas, ink = ('#0b0a0f', '#f7f5f0') if dark else ('#faf8f5', '#121116')
    image = Image.new('RGB', (1200, 630), canvas)
    draw = ImageDraw.Draw(image)
    font_path = (
        Path(settings.BASE_DIR) / 'apps/events/static/events/fonts/poppins-latin-600-normal.woff2'
    )
    if section == 'mapa':
        grid = '#302b33' if dark else '#ddd9ce'
        for offset in range(-300, 1500, 150):
            draw.line((offset, 0, offset + 380, 630), fill=grid, width=3)
        for y in range(90, 630, 100):
            draw.line((0, y, 1200, y - 60), fill=grid, width=3)
        draw.line(
            [(100, 540), (370, 430), (540, 480), (830, 200), (1100, 100)], fill='#b83730', width=12
        )
        for x, y in ((100, 540), (370, 430), (830, 200), (1100, 100)):
            draw.ellipse((x - 14, y - 14, x + 14, y + 14), fill=ink)
        draw.rounded_rectangle((65, 65, 800, 340), radius=24, fill=canvas)
    draw.arc((85, 90, 175, 180), 0, 270, fill=ink, width=18)
    draw.rounded_rectangle((160, 84, 199, 123), radius=7, fill='#b83730')
    draw.ellipse((160, 160, 182, 182), fill='#b83730')
    draw.text((85, 225), 'Radar Cultural', font=ImageFont.truetype(str(font_path), 64), fill=ink)
    if section == 'mapa':
        draw.text(
            (85, 315),
            'Explora el mapa cultural',
            font=ImageFont.truetype(str(font_path), 27),
            fill=ink,
        )
    output = BytesIO()
    image.save(output, 'PNG', optimize=True)
    return output.getvalue()


@require_safe
def section_image(request, section):
    if section not in SECTIONS:
        raise Http404
    label, title = SECTIONS[section]
    response = HttpResponse(
        (
            entry_png(section, dark=request.GET.get('theme') == 'dark')
            if section in {'inicio', 'mapa'}
            else social_png(label, title, dark=request.GET.get('theme') == 'dark')
        ),
        content_type='image/png',
    )
    response['Cache-Control'] = 'public, max-age=3600'
    return response


@require_safe
def event_image(request, slug):
    event = get_object_or_404(Event.objects.public().select_related('place'), slug=slug)
    # Reuse only an already prepared local image referenced by this public event.
    # No remote downloads or untrusted filesystem paths while serving a crawler.
    if event.include_image_in_open_data:
        match = re.fullmatch(
            r'.*/media/events/([a-f0-9]{64})\.webp', urlsplit(event.image_url).path
        )
        if match:
            path = Path(settings.REVIEWED_IMAGE_CACHE_ROOT) / (match.group(1) + '.webp')
            try:
                with Image.open(path) as original:
                    background = Image.new('RGB', (1200, 630), '#171c1b')
                    photo = ImageOps.contain(original.convert('RGB'), (1200, 630))
                    background.paste(photo, ((1200 - photo.width) // 2, (630 - photo.height) // 2))
                    output = BytesIO()
                    background.save(output, 'PNG', optimize=True)
                response = HttpResponse(output.getvalue(), content_type='image/png')
                response['Cache-Control'] = 'no-store'
                return response
            except OSError:
                pass
    date = event.starts_at.astimezone(ZoneInfo(event.time_zone or 'UTC')).strftime(
        '%d/%m/%Y · %H:%M %Z'
    )
    place = (
        event.place.name
        if event.place_id
        else 'En línea'
        if event.attendance_mode == Event.ATTENDANCE_ONLINE
        else ''
    )
    response = HttpResponse(
        social_png(
            'En la agenda',
            event.title,
            f'{date} · {place}',
            event.title.startswith('DEMO'),
            request.GET.get('theme') == 'dark',
        ),
        content_type='image/png',
    )
    # Re-check public visibility on every request, including withdrawals and parent visibility.
    response['Cache-Control'] = 'no-store'
    return response
