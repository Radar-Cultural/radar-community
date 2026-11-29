"""Private reminders with bounded delivery and provider restrictions; never log endpoints."""

import base64
import hashlib
import ipaddress
import json
import socket
from datetime import timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone, translation
from django.utils.formats import date_format

from apps.events.models import Event

from .models import Bookmark, Notification, NotificationSettings, PushDelivery, PushSubscription

# Chrome also supplies this exact Google endpoint in documented field trials.
# https://chromium.googlesource.com/chromium/src/+/master/testing/variations/
PROVIDERS = {
    'fcm.googleapis.com',
    'jmt17.google.com',
    'updates.push.services.mozilla.com',
    'web.push.apple.com',
}


def validate_endpoint(value, *, resolve=False):
    try:
        parsed = urlsplit(value)
        valid = (
            parsed.scheme == 'https'
            and parsed.hostname in PROVIDERS
            and parsed.port in (443, None)
            and parsed.username is None
            and parsed.password is None
            and not parsed.fragment
            and (
                parsed.hostname != 'jmt17.google.com'
                or parsed.path.startswith(('/fcm/send/', '/wp/'))
            )
            and len(value) <= 2048
            and len(parsed.path) > 1
            and not any(ord(c) < 33 for c in value)
        )
        if not valid:
            raise ValueError
        if resolve:
            addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
            if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
                raise ValueError
    except (ValueError, OSError) as error:
        raise ValidationError('Proveedor push no admitido o no disponible.') from error
    return value


def validate_keys(keys):
    try:
        from cryptography.hazmat.primitives.asymmetric import ec

        if set(keys) != {'p256dh', 'auth'}:
            raise ValueError
        decoded = {}
        for name, value in keys.items():
            if not isinstance(value, str) or len(value) > 128:
                raise ValueError
            decoded[name] = base64.b64decode(
                value + '=' * (-len(value) % 4), altchars=b'-_', validate=True
            )
        if len(decoded['auth']) != 16:
            raise ValueError
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), decoded['p256dh'])
    except (ValueError, TypeError) as error:
        raise ValidationError('Claves de suscripción inválidas.') from error
    return keys


def available():
    return bool(
        settings.WEB_PUSH_ENABLED and settings.WEB_PUSH_PRIVATE_KEY and settings.WEB_PUSH_PUBLIC_KEY
    )


def enqueue(user, event, kind, fingerprint, *, subscription=None):
    note, _ = Notification.objects.get_or_create(
        user=user,
        fingerprint=fingerprint,
        defaults={
            'event': event,
            'kind': kind,
            'event_start': event.starts_at if event else None,
            'event_status': event.event_status if event else '',
        },
    )
    devices = [subscription] if subscription else PushSubscription.objects.filter(user=user)
    for device in devices:
        PushDelivery.objects.get_or_create(
            notification=note, subscription=device, defaults={'next_attempt_at': timezone.now()}
        )
    return note


def scan_reminders(limit=500):
    now = timezone.now()
    public = Event.objects.public().values('pk')
    # Oldest updated work first, bounded on every invocation. No private event content escapes.
    query = (
        Bookmark.objects.filter(
            event_id__in=public,
            reminder_minutes__isnull=False,
            user__is_active=True,
            user__notificationsettings__enabled=True,
        )
        .select_related('event', 'user')
        .order_by('checked_at', 'created_at')
    )
    processed = 0
    # Iterator scans all bookmarks with bounded memory; the command caps emitted work.
    for bookmark in query.iterator(chunk_size=200):
        if processed >= limit:
            break
        processed += 1
        Bookmark.objects.filter(pk=bookmark.pk).update(checked_at=now)
        event = bookmark.event
        changed = (
            bookmark.observed_start != event.starts_at
            or bookmark.observed_status != event.event_status
        )
        kind = 'change' if changed else 'reminder'
        if not changed and event.event_status in {Event.STATUS_CANCELLED, Event.STATUS_POSTPONED}:
            continue
        if not changed and not (
            event.starts_at - timedelta(minutes=bookmark.reminder_minutes)
            <= now
            <= event.starts_at + timedelta(minutes=10)
        ):
            continue
        signature = f'{bookmark.pk}:{kind}:{event.starts_at.isoformat()}:{event.event_status}'
        fingerprint = hashlib.sha256(signature.encode()).hexdigest()
        with transaction.atomic():
            enqueue(bookmark.user, event, kind, fingerprint)
            if changed:
                Bookmark.objects.filter(pk=bookmark.pk).update(
                    observed_start=event.starts_at, observed_status=event.event_status
                )
    return processed


MESSAGES = {
    'es': {
        'reminder': 'Tu evento se acerca',
        'change': 'Cambió un evento guardado',
        'test': 'Las notificaciones de Radar están listas',
    },
    'en': {
        'reminder': 'Your event is coming up',
        'change': 'A saved event has changed',
        'test': 'Radar notifications are ready',
    },
    'fr': {
        'reminder': 'Votre événement approche',
        'change': 'Un événement enregistré a changé',
        'test': 'Les notifications Radar sont prêtes',
    },
    'pt': {
        'reminder': 'Seu evento está chegando',
        'change': 'Um evento salvo mudou',
        'test': 'As notificações do Radar estão prontas',
    },
}


def payload(note, *, delivery=True):
    pref = NotificationSettings.objects.filter(user=note.user).first()
    language = pref.language if pref else 'es'
    messages = MESSAGES.get(language, MESSAGES['es'])
    event = Event.objects.public().filter(pk=note.event_id).first() if note.event_id else None
    if note.event_id and not event:
        return None
    if (
        event
        and note.kind == 'reminder'
        and (
            event.starts_at != note.event_start
            or event.event_status in {Event.STATUS_CANCELLED, Event.STATUS_POSTPONED}
        )
    ):
        return None
    body = 'Radar Cultural'
    if event:
        with translation.override(language), timezone.override(ZoneInfo(event.time_zone or 'UTC')):
            date = date_format(timezone.localtime(event.starts_at), 'SHORT_DATETIME_FORMAT')
            status = translation.gettext(event.get_event_status_display())
            body = f'{event.title[:150]} · {date} {event.time_zone or "UTC"} · {status}'
    return {
        'title': messages[note.kind],
        'body': body,
        'url': '/eventos/' + event.slug + '/' if event else '/cuenta/',
        'tag': str(note.pk),
    }


def send_push(subscription, data):
    import requests
    from pywebpush import webpush

    validate_endpoint(subscription.endpoint, resolve=True)

    class RestrictedSession(requests.Session):
        def request(self, method, url, **kwargs):
            validate_endpoint(url)
            kwargs['allow_redirects'] = False
            return super().request(method, url, **kwargs)

    with RestrictedSession() as session:
        session.trust_env = False
        response = webpush(
            subscription_info={'endpoint': subscription.endpoint, 'keys': subscription.keys},
            data=json.dumps(data),
            vapid_private_key=settings.WEB_PUSH_PRIVATE_KEY,
            vapid_claims={'sub': settings.WEB_PUSH_CONTACT},
            requests_session=session,
            timeout=10,
            ttl=3600,
        )
        return response.status_code


def deliver(limit=100):
    if not available():
        return {'sent': 0, 'failed': 0, 'disabled': True}
    stats = {'sent': 0, 'failed': 0, 'disabled': False}
    for _ in range(limit):
        now = timezone.now()
        with transaction.atomic():
            item = (
                PushDelivery.objects.select_for_update(skip_locked=True)
                .filter(delivered_at__isnull=True, failed=False, next_attempt_at__lte=now)
                .order_by('next_attempt_at', 'pk')
                .first()
            )
            if not item:
                break
            item.attempts += 1
            item.next_attempt_at = now + timedelta(minutes=2)
            item.save(update_fields=['attempts', 'next_attempt_at'])
        # Re-check consent, owner and public visibility after claiming; no network under DB lock.
        item = (
            PushDelivery.objects.select_related('notification__user', 'subscription')
            .filter(pk=item.pk)
            .first()
        )
        if not item:
            continue
        pref = NotificationSettings.objects.filter(
            user=item.subscription.user, enabled=True
        ).exists()
        data = payload(item.notification)
        if (
            not pref
            or not item.subscription.user.is_active
            or not data
            or item.subscription.user_id != item.notification.user_id
        ):
            PushDelivery.objects.filter(pk=item.pk).update(failed=True)
            continue
        status = None
        try:
            status = send_push(item.subscription, data)
        except Exception as error:
            # Provider error bodies and endpoint URLs are confidential: never serialize errors.
            response = getattr(error, 'response', None)
            status = getattr(response, 'status_code', None)
        if status is not None and 200 <= status < 300:
            PushDelivery.objects.filter(pk=item.pk).update(delivered_at=timezone.now())
            stats['sent'] += 1
        elif status in (404, 410):
            PushSubscription.objects.filter(pk=item.subscription_id).delete()
            stats['failed'] += 1
        else:
            PushDelivery.objects.filter(pk=item.pk).update(
                failed=item.attempts >= 4
                or (status is not None and 300 <= status < 500 and status != 429),
                next_attempt_at=now + timedelta(minutes=min(60, 2**item.attempts)),
            )
            stats['failed'] += 1
    Notification.objects.filter(created_at__lt=timezone.now() - timedelta(days=90)).delete()
    Notification.objects.filter(
        kind='test', created_at__lt=timezone.now() - timedelta(days=1)
    ).delete()
    return stats
