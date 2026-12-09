"""Radar-only invitation transport. Never log payloads, tokens or provider responses."""

import json
import uuid
from datetime import UTC, timedelta
from html import escape
from urllib.parse import urlsplit

import requests
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from apps.accounts.models import AccountDelivery, InvitationDelivery, MailDailyBudget

from .teams import has_membership


class MailUnavailable(Exception):
    pass


def configuration():
    """Fail closed without disclosing invalid configuration or reading external services."""
    if not settings.TRANSACTIONAL_EMAIL_ENABLED:
        return None
    try:
        URLValidator(schemes=('http', 'https'))(settings.FRONTEND_ORIGIN)
        origin = urlsplit(settings.FRONTEND_ORIGIN)
        if (
            not origin.hostname
            or origin.username
            or origin.password
            or origin.path not in ('', '/')
            or origin.query
            or origin.fragment
            or origin.scheme not in ('http', 'https')
            or (origin.scheme != 'https' and not settings.DEBUG)
        ):
            return None
        sender = settings.TRANSACTIONAL_EMAIL_FROM
        validate_email(sender)
        if any(c in sender + settings.RESEND_API_KEY for c in '\r\n'):
            return None
        if (
            not settings.RESEND_API_KEY.strip()
            or not 1 <= settings.TRANSACTIONAL_EMAIL_DAILY_LIMIT <= 100
        ):
            return None
        cipher = MultiFernet(
            [
                Fernet(key)
                for key in [
                    settings.TRANSACTIONAL_EMAIL_KEY,
                    *settings.TRANSACTIONAL_EMAIL_PREVIOUS_KEYS,
                ]
            ]
        )
    except (ValueError, TypeError, ValidationError):
        return None
    return cipher


def available():
    return configuration() is not None


@sensitive_variables()
def queue_invitation(invitation, token):
    cipher = configuration()
    if cipher is None:
        raise ValueError('mail_unavailable')
    url = f'{settings.FRONTEND_ORIGIN}/cuenta/#invite={token}'
    name = invitation.organization.official_name
    role = 'administración' if invitation.role == 'admin' else 'edición de borradores'
    expiry = invitation.expires_at.astimezone(UTC).strftime('%Y-%m-%d %H:%M UTC')
    text = (
        f'Tienes una invitación a {name} en Radar Cultural, con rol de {role}.\n'
        f'Caduca el {expiry}. Accede con el correo destinatario y acepta explícitamente:\n'
        f'{url}\nSi no la esperabas, ignora este mensaje. No compartas el enlace.\n'
        'La membresía no concede permiso editorial para publicar eventos.'
    )
    html = (
        f'<p>Tienes una invitación a <strong>{escape(name)}</strong> en Radar Cultural, '
        f'con rol de {escape(role)}.</p><p>Caduca el {expiry}.</p>'
        f'<p><a href="{escape(url, quote=True)}">Revisar invitación</a></p>'
        '<p>Accede con el correo destinatario y acepta explícitamente. '
        'Si no la esperabas, ignora este mensaje. No compartas el enlace. '
        'La membresía no concede permiso editorial para publicar eventos.</p>'
    )
    payload = {
        'from': f'Radar Cultural <{settings.TRANSACTIONAL_EMAIL_FROM}>',
        'to': [invitation.email],
        'subject': 'Invitación de equipo · Radar Cultural',
        'text': text,
        'html': html,
    }
    return InvitationDelivery.objects.create(
        invitation=invitation,
        encrypted_payload=cipher.encrypt(json.dumps(payload, ensure_ascii=False).encode()).decode(),
    )


def cancel_pending(invitation):
    InvitationDelivery.objects.filter(
        invitation=invitation, state__in=('queued', 'processing')
    ).update(
        state='cancelled',
        encrypted_payload='',
        lease_id=None,
        lease_until=None,
        finished_at=timezone.now(),
        error_code='invitation_unavailable',
    )


def usable(invitation, now):
    return (
        not invitation.revoked_at
        and not invitation.accepted_at
        and invitation.expires_at > now
        and invitation.organization.is_verified
        and invitation.invited_by_id
        and has_membership(invitation.invited_by, invitation.organization, admin=True)
    )


def finish(delivery, state, code='', provider_id=''):
    delivery.state = state
    delivery.error_code = code
    delivery.provider_id = provider_id
    delivery.encrypted_payload = ''
    delivery.lease_id = None
    delivery.lease_until = None
    delivery.finished_at = timezone.now()
    delivery.save()


@transaction.atomic
def claim():
    now = timezone.now()
    # Serializing the small per-day budget also bounds concurrent worker attempts.
    budget, _ = MailDailyBudget.objects.get_or_create(day=now.astimezone(UTC).date())
    budget = MailDailyBudget.objects.select_for_update().get(pk=budget.pk)
    candidates = []
    for model in (InvitationDelivery, AccountDelivery):
        query = model.objects.filter(
            Q(state='queued', next_attempt_at__lte=now)
            | Q(state='processing', lease_until__lte=now)
        ).order_by('next_attempt_at', 'id')
        query = (
            query.select_for_update(skip_locked=True)
            if connection.features.has_select_for_update_skip_locked
            else query.select_for_update()
        )
        candidate = query.first()
        if candidate:
            candidates.append(candidate)
    delivery = (
        min(candidates, key=lambda item: (item.next_attempt_at, str(item.pk)))
        if candidates
        else None
    )
    if delivery is None:
        return None
    if isinstance(delivery, InvitationDelivery):
        current = usable(delivery.invitation, now)
    else:
        from .account_security import delivery_usable

        current = delivery_usable(delivery, now)
    if not current:
        finish(
            delivery,
            'cancelled',
            'invitation_unavailable'
            if isinstance(delivery, InvitationDelivery)
            else 'challenge_unavailable',
        )
        return delivery
    if delivery.attempts >= 6 or (
        delivery.first_attempt_at and now >= delivery.first_attempt_at + timedelta(hours=23)
    ):
        finish(delivery, 'failed', 'retry_window_exhausted')
        return delivery
    if budget.reserved >= settings.TRANSACTIONAL_EMAIL_DAILY_LIMIT:
        # Don't loop on this delivery or discard an invitation at the daily limit.
        return None
    budget.reserved += 1
    budget.save(update_fields=('reserved',))
    delivery.state = 'processing'
    delivery.attempts += 1
    delivery.first_attempt_at = delivery.first_attempt_at or now
    delivery.lease_id = uuid.uuid4()
    delivery.lease_until = now + timedelta(seconds=120)
    delivery.save()
    return delivery


@sensitive_variables()
def send(payload, key):
    """Only a fixed HTTPS endpoint; provider errors never leave this boundary."""
    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.post(
                'https://api.resend.com/emails',
                json=payload,
                headers={
                    'Authorization': f'Bearer {settings.RESEND_API_KEY}',
                    'Idempotency-Key': key,
                },
                timeout=(3, 10),
                allow_redirects=False,
                stream=True,
            ) as response:
                if response.status_code == 200:
                    try:
                        chunks = []
                        size = 0
                        for chunk in response.iter_content(chunk_size=4096):
                            size += len(chunk)
                            if size > 16384:
                                return 'retry', 'invalid_response', 60
                            chunks.append(chunk)
                        provider_id = str(uuid.UUID(json.loads(b''.join(chunks))['id']))
                        return 'accepted', provider_id, 0
                    except (ValueError, KeyError, TypeError):
                        return 'retry', 'invalid_response', 60
                if response.status_code in (408, 409, 425, 429) or response.status_code >= 500:
                    value = response.headers.get('Retry-After', '')
                    delay = (
                        min(int(value), 3600)
                        if value.isascii() and value.isdigit() and len(value) < 8
                        else 60
                    )
                    return 'retry', 'provider_busy', max(30, delay)
                return 'failed', 'provider_rejected', 0
    except (requests.RequestException, OSError, ValueError):
        return 'retry', 'network_error', 60


@sensitive_variables()
def deliver_one():
    cipher = configuration()
    if cipher is None:
        return None
    delivery = claim()
    if delivery is None or delivery.state != 'processing':
        return delivery.state if delivery else None
    lease = delivery.lease_id
    model = type(delivery)
    try:
        payload = json.loads(cipher.decrypt(delivery.encrypted_payload.encode()))
    except (InvalidToken, ValueError, TypeError):
        result, value, delay = 'failed', 'payload_unreadable', 0
    else:
        # Recheck cancellation immediately before network without holding a transaction during HTTP.
        if not model.objects.filter(pk=delivery.pk, state='processing', lease_id=lease).exists():
            return 'cancelled'
        namespace = (
            'radar-invitation' if isinstance(delivery, InvitationDelivery) else 'radar-account'
        )
        result, value, delay = send(payload, f'{namespace}/{delivery.pk}')
    with transaction.atomic():
        current = model.objects.select_for_update().filter(pk=delivery.pk).first()
        if current is None:
            return 'cancelled'
        if current.state != 'processing' or current.lease_id != lease:
            return current.state
        if result == 'accepted':
            finish(current, 'accepted', provider_id=value)
        elif result == 'failed':
            finish(current, 'failed', value)
        else:
            current.state = 'queued'
            current.error_code = value
            current.next_attempt_at = timezone.now() + timedelta(
                seconds=max(delay, 30 * 2**current.attempts)
            )
            current.lease_id = None
            current.lease_until = None
            current.save()
        return current.state
