"""One-use account proofs. No token, password, recipient or provider-body logging."""

import hashlib
import secrets
from datetime import UTC, timedelta
from html import escape

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.debug import sensitive_variables

from apps.accounts.models import AccountChallenge, AccountDelivery, AccountSecurityQuota, User

from . import mail

INVALID = 'El enlace caducó, ya se usó o no está disponible para esta cuenta.'
ACCEPTED = (
    'Si la solicitud corresponde a una cuenta disponible, se preparará '
    'un correo. Revisa tu buzón; la recepción no está garantizada.'
)


def enabled():
    return settings.ACCOUNT_SECURITY_ENABLED


def requests_available():
    return enabled() and mail.available()


def fingerprint(value, purpose):
    return salted_hmac(f'radar.account-security.{purpose}', value, algorithm='sha256').hexdigest()


def credential_fingerprint(user):
    return fingerprint(user.password if user else 'unavailable', 'credential')


def email_fingerprint(email):
    return fingerprint(email.strip().casefold(), 'email')


def reserve_request(email, now):
    """Called inside the intake transaction: global -> recipient -> user lock order."""
    utc = now.astimezone(UTC)
    for scope, ceiling in [
        ('global:' + utc.strftime('%Y-%m-%d'), 1000),
        ('recipient:' + utc.strftime('%Y-%m-%dT%H') + ':' + email, 3),
    ]:
        key = fingerprint(scope, 'quota')
        quota, _ = AccountSecurityQuota.objects.get_or_create(
            key=key, defaults={'expires_at': now + timedelta(hours=48)}
        )
        quota = AccountSecurityQuota.objects.select_for_update().get(pk=quota.pk)
        if quota.used >= ceiling:
            return False
        quota.used += 1
        quota.save(update_fields=('used',))
    return True


@transaction.atomic
@sensitive_variables()
def request_challenge(*, email, purpose, language='es', actor=None):
    if not requests_available():
        raise mail.MailUnavailable()
    if purpose not in {'verify', 'reset'} or language not in {'es', 'en', 'fr', 'pt'}:
        raise ValidationError('Solicitud inválida.')
    if purpose == 'verify' and actor is None:
        raise ValidationError(INVALID)
    email = email.strip().casefold()
    now = timezone.now()
    if not reserve_request(email, now):
        return
    query = User.objects.select_for_update().filter(email=email, is_active=True)
    if purpose == 'verify':
        query = query.filter(pk=actor.pk)
    user = query.first()
    if user and purpose == 'verify' and user.email_verified:
        return
    if user and purpose == 'reset' and not user.has_usable_password():
        user = None
    # Same shape and crypto/DB work for reset addresses with no eligible account.
    token = secrets.token_urlsafe(32)
    challenge = AccountChallenge.objects.create(
        user=user,
        purpose=purpose,
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        email_fingerprint=email_fingerprint(email),
        credential_fingerprint=credential_fingerprint(user),
        language=language,
        expires_at=now + (timedelta(hours=24) if purpose == 'verify' else timedelta(minutes=30)),
    )
    queue_message(challenge, email=email, token=token)


def challenge_usable(challenge, now):
    user = challenge.user
    return bool(
        user
        and user.is_active
        and (challenge.purpose != 'reset' or user.has_usable_password())
        and not challenge.revoked_at
        and not challenge.consumed_at
        and challenge.expires_at > now
        and constant_time_compare(challenge.email_fingerprint, email_fingerprint(user.email))
        and constant_time_compare(challenge.credential_fingerprint, credential_fingerprint(user))
    )


def delivery_usable(delivery, now, *, require_enabled=True):
    if require_enabled and not enabled():
        return False
    challenge = delivery.challenge
    if delivery.kind == 'link':
        return challenge_usable(challenge, now)
    user = challenge.user
    return bool(
        user
        and user.is_active
        and challenge.purpose == 'reset'
        and challenge.consumed_at
        and challenge.consumed_at + timedelta(hours=24) > now
        and constant_time_compare(challenge.email_fingerprint, email_fingerprint(user.email))
    )


def invalidate_challenges(user, *, purpose=None):
    now = timezone.now()
    query = AccountChallenge.objects.filter(user=user)
    if purpose:
        query = query.filter(purpose=purpose)
    query.filter(consumed_at__isnull=True, revoked_at__isnull=True).update(revoked_at=now)
    AccountDelivery.objects.filter(challenge__in=query, state__in=('queued', 'processing')).update(
        state='cancelled',
        encrypted_payload='',
        lease_id=None,
        lease_until=None,
        error_code='challenge_unavailable',
        finished_at=now,
    )


def locked_challenge(token, purpose):
    item = AccountChallenge.objects.filter(
        token_hash=hashlib.sha256(token.encode()).hexdigest(), purpose=purpose
    ).first()
    if item is None or item.user_id is None:
        raise ValidationError(INVALID)
    # Every account mutation locks user before challenge; the mail worker only reads user.
    user = User.objects.select_for_update().filter(pk=item.user_id).first()
    item = AccountChallenge.objects.select_for_update().filter(pk=item.pk).first()
    if not user or not item:
        raise ValidationError(INVALID)
    item.user = user
    if not challenge_usable(item, timezone.now()):
        raise ValidationError(INVALID)
    return user, item


@transaction.atomic
@sensitive_variables()
def verify_email(token, *, actor):
    if not enabled():
        raise mail.MailUnavailable()
    user, item = locked_challenge(token, 'verify')
    if user.pk != actor.pk:
        raise ValidationError(INVALID)
    user.email_verified_at = timezone.now()
    user.verified_email_digest = hashlib.sha256(user.email.strip().casefold().encode()).hexdigest()
    user.save(update_fields=('email_verified_at', 'verified_email_digest'))
    item.consumed_at = timezone.now()
    item.save(update_fields=('consumed_at',))
    invalidate_challenges(user, purpose='verify')


@transaction.atomic
@sensitive_variables()
def reset_password(token, *, password, confirmation):
    if not enabled():
        raise mail.MailUnavailable()
    user, item = locked_challenge(token, 'reset')
    if password != confirmation:
        raise ValidationError('Las contraseñas deben coincidir.')
    validate_password(password, user=user)
    user.set_password(password)
    user.save(update_fields=('password',))
    item.consumed_at = timezone.now()
    item.save(update_fields=('consumed_at',))
    invalidate_challenges(user)
    from apps.notifications.models import NotificationSettings, PushSubscription

    NotificationSettings.objects.filter(user=user).update(enabled=False)
    PushSubscription.objects.filter(user=user).delete()
    queue_message(item, email=user.email, kind='password_changed')


# Fixed templates, no account name, password, arbitrary subject, sender or destination URL.
MESSAGES = {
    'es': {
        'verify': (
            'Verifica tu correo',
            'Abre el enlace, accede a tu cuenta y confirma tu correo.',
        ),
        'reset': (
            'Recupera tu acceso',
            'Abre el enlace y elige una contraseña nueva. No se cambia nada hasta que confirmes.',
        ),
        'password_changed': (
            'Tu contraseña se actualizó',
            (
                'Se cambió la contraseña de tu cuenta. Las sesiones anteriores y '
                'dispositivos push se revocaron. Accede de nuevo para configurar '
                'notificaciones.'
            ),
        ),
        'footer': (
            'No compartas este enlace. Si no solicitaste la acción, contacta al'
            ' responsable desde Radar Cultural.'
        ),
    },
    'en': {
        'verify': ('Verify your email', 'Open the link, sign in and confirm your email.'),
        'reset': (
            'Recover your access',
            'Open the link and choose a new password. Nothing changes until you confirm.',
        ),
        'password_changed': (
            'Your password was updated',
            (
                'Your account password changed. Previous sessions and push devices '
                'were revoked. Sign in again to configure notifications.'
            ),
        ),
        'footer': (
            'Do not share this link. If you did not request this action, '
            'contact the operator through Radar Cultural.'
        ),
    },
    'fr': {
        'verify': (
            'Vérifiez votre courriel',
            'Ouvrez le lien, connectez-vous et confirmez votre courriel.',
        ),
        'reset': (
            'Récupérez votre accès',
            (
                'Ouvrez le lien et choisissez un nouveau mot de passe. Rien ne '
                'change avant votre confirmation.'
            ),
        ),
        'password_changed': (
            'Votre mot de passe a été modifié',
            (
                'Le mot de passe de votre compte a changé. Les anciennes sessions '
                'et les appareils push ont été révoqués. Reconnectez-vous pour '
                'configurer les notifications.'
            ),
        ),
        'footer': (
            'Ne partagez pas ce lien. Si vous n’avez pas demandé cette action, '
            'contactez le responsable via Radar Cultural.'
        ),
    },
    'pt': {
        'verify': (
            'Verifique seu e-mail',
            'Abra o link, entre na sua conta e confirme seu e-mail.',
        ),
        'reset': (
            'Recupere seu acesso',
            'Abra o link e escolha uma nova senha. Nada muda até você confirmar.',
        ),
        'password_changed': (
            'Sua senha foi atualizada',
            (
                'A senha da sua conta mudou. Sessões anteriores e dispositivos push'
                ' foram revogados. Entre novamente para configurar notificações.'
            ),
        ),
        'footer': (
            'Não compartilhe este link. Se não solicitou a ação, entre em '
            'contato com o responsável pelo Radar Cultural.'
        ),
    },
}


@sensitive_variables()
def queue_message(challenge, *, email, token=None, kind='link'):
    import json

    cipher = mail.configuration()
    if cipher is None:
        # Confirming a delivered proof must work even if sending becomes unavailable.
        return AccountDelivery.objects.create(
            challenge=challenge,
            kind=kind,
            state='failed',
            error_code='mail_unavailable',
            encrypted_payload='',
            finished_at=timezone.now(),
        )
    messages = MESSAGES[challenge.language]
    subject, body = messages[challenge.purpose if kind == 'link' else kind]
    suffix = f'#{challenge.purpose}={token}' if kind == 'link' else ''
    url = f'{settings.FRONTEND_ORIGIN}/cuenta/{suffix}'
    ignore = {
        'es': 'Si no solicitaste el enlace, ignóralo: tu cuenta sigue igual. No lo compartas.',
        'en': (
            'If you did not request this link, ignore it: '
            'your account is unchanged. Do not share it.'
        ),
        'fr': (
            'Si vous n’avez pas demandé ce lien, ignorez-le : '
            'votre compte reste inchangé. Ne le partagez pas.'
        ),
        'pt': 'Se não solicitou o link, ignore-o: sua conta continua igual. Não o compartilhe.',
    }
    footer = ignore[challenge.language] if kind == 'link' else messages['footer']
    text = f'{body}\n{url}\n{footer}'
    if kind == 'link':
        expiry = challenge.expires_at.astimezone(UTC).isoformat()
        text += '\n' + expiry
        body += ' · ' + expiry
    html = (
        f'<p>{escape(body)}</p><p><a href="{escape(url, quote=True)}">Radar Cultural</a></p>'
        f'<p>{escape(footer)}</p>'
    )
    payload = {
        'from': f'Radar Cultural <{settings.TRANSACTIONAL_EMAIL_FROM}>',
        'to': [email],
        'subject': f'{subject} · Radar Cultural',
        'text': text,
        'html': html,
    }
    return AccountDelivery.objects.create(
        challenge=challenge,
        kind=kind,
        encrypted_payload=cipher.encrypt(json.dumps(payload, ensure_ascii=False).encode()).decode(),
    )
