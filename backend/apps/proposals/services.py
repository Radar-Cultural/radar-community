from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Proposal, ProposalTransition
from .validation import fingerprint, github_issue_url, plain_text, proposal_links


class ProposalConflict(Exception):
    pass


class ProposalQuota(Exception):
    pass


def _enabled():
    if not getattr(settings, 'COMMUNITY_PROPOSALS_ENABLED', False):
        raise PermissionDenied('La recepción nativa está desactivada por configuración.')


def _lock_author(actor):
    if not actor.is_authenticated or not actor.is_active:
        raise PermissionDenied('Se requiere una cuenta activa.')
    return get_object_or_404(
        get_user_model().objects.select_for_update(), pk=actor.pk, is_active=True
    )


def _content(fields, previous=None):
    values = {
        'kind': fields.get('kind', previous.kind if previous else ''),
        'title': plain_text(
            fields.get('title', previous.title if previous else ''), maximum=180, field='title'
        ),
        'body': plain_text(
            fields.get('body', previous.body if previous else ''), maximum=6000, field='body'
        ),
        'links': proposal_links(fields.get('links', previous.links if previous else [])),
    }
    if values['kind'] not in dict(Proposal.KIND_CHOICES):
        raise ValidationError({'kind': 'Selecciona sugerencia o propuesta.'})
    values['fingerprint'] = fingerprint(values['title'], values['body'])
    return values


def _duplicate(author, value, exclude=None):
    queryset = Proposal.objects.filter(
        author=author, fingerprint=value, state__in=Proposal.ACTIVE_STATES
    )
    if exclude:
        queryset = queryset.exclude(pk=exclude)
    if queryset.exists():
        raise ProposalConflict('Ya existe una propuesta activa tuya con ese título y contenido.')


def _own(actor, pk):
    return get_object_or_404(Proposal.objects.select_for_update(), pk=pk, author=actor)


def _save(proposal):
    proposal.full_clean()
    try:
        with transaction.atomic():
            proposal.save()
    except IntegrityError as error:
        raise ProposalConflict('Ya existe una propuesta activa equivalente.') from error


def _record(proposal, actor, action, previous, reason=''):
    ProposalTransition.objects.create(
        proposal=proposal,
        actor=actor,
        action=action,
        previous_state=previous,
        new_state=proposal.state,
        reason=reason,
    )


@transaction.atomic
def create_proposal(*, actor, fields):
    _enabled()
    author = _lock_author(actor)
    values = _content(fields)
    _duplicate(author, values['fingerprint'])
    if (
        Proposal.objects.filter(
            author=author, state__in=(Proposal.STATE_DRAFT, Proposal.STATE_SUBMITTED)
        ).count()
        >= 20
    ):
        raise ProposalQuota('Conserva como máximo veinte borradores o envíos pendientes.')
    proposal = Proposal(author=author, **values)
    _save(proposal)
    return proposal


@transaction.atomic
def edit_proposal(*, actor, pk, fields):
    _enabled()
    author = _lock_author(actor)
    proposal = _own(author, pk)
    if proposal.state != Proposal.STATE_DRAFT:
        raise ProposalConflict('Sólo se pueden editar borradores nuevos o devueltos.')
    values = _content(fields, proposal)
    _duplicate(author, values['fingerprint'], exclude=proposal.pk)
    for key, value in values.items():
        setattr(proposal, key, value)
    proposal.consented_at = None
    proposal.terms_version = ''
    proposal.conduct_version = ''
    _save(proposal)
    return proposal


@transaction.atomic
def submit_proposal(*, actor, pk, confirms_publication, confirms_conduct):
    _enabled()
    author = _lock_author(actor)
    proposal = _own(author, pk)
    if proposal.state != Proposal.STATE_DRAFT:
        raise ProposalConflict('Sólo se envían borradores.')
    if confirms_publication is not True or confirms_conduct is not True:
        raise ValidationError({'detail': 'Confirma publicación y código de conducta tras revisar.'})
    _content({}, proposal)
    now = timezone.now()
    if (
        ProposalTransition.objects.filter(
            actor=author,
            action=ProposalTransition.ACTION_SUBMIT,
            created_at__gte=now - timedelta(hours=24),
        ).count()
        >= 5
    ):
        raise ProposalQuota('Puedes enviar como máximo cinco propuestas en 24 horas.')
    proposal.state = Proposal.STATE_SUBMITTED
    proposal.submitted_at = now
    proposal.consented_at = now
    proposal.terms_version = settings.PUBLICATION_TERMS_VERSION
    proposal.conduct_version = settings.PUBLICATION_CONDUCT_VERSION
    _save(proposal)
    _record(proposal, author, ProposalTransition.ACTION_SUBMIT, Proposal.STATE_DRAFT)
    return proposal


@transaction.atomic
def withdraw_proposal(*, actor, pk, discard=False):
    author = _lock_author(actor)
    proposal = _own(author, pk)
    if proposal.state == Proposal.STATE_WITHDRAWN:
        return proposal
    if discard and proposal.state != Proposal.STATE_DRAFT:
        raise ProposalConflict(
            'Sólo se descartan borradores; usa retirar para envíos o publicaciones.'
        )
    if not discard and proposal.state == Proposal.STATE_DRAFT:
        raise ProposalConflict('El borrador no se ha enviado; usa descartar.')
    previous = proposal.state
    proposal.state = Proposal.STATE_WITHDRAWN
    proposal.withdrawn_at = timezone.now()
    _save(proposal)
    _record(
        proposal,
        author,
        ProposalTransition.ACTION_DISCARD if discard else ProposalTransition.ACTION_WITHDRAW,
        previous,
    )
    return proposal


def can_moderate(actor):
    return (
        actor.is_authenticated and actor.is_active and actor.has_perm('proposals.moderate_proposal')
    )


@transaction.atomic
def moderate_proposal(*, actor, pk, action, reason, issue_url=None):
    if not can_moderate(actor):
        raise PermissionDenied('Se requiere permiso editorial para moderar propuestas.')
    if action != ProposalTransition.ACTION_WITHDRAW:
        _enabled()
    reason = plain_text(reason, maximum=2000, field='reason')
    if len(reason) < 10:
        raise ValidationError({'reason': 'Documenta el motivo con al menos diez caracteres.'})
    # Follow the author -> proposal lock order used by all browser mutations.
    author_id = get_object_or_404(Proposal.objects.only('author_id'), pk=pk).author_id
    if author_id:
        get_user_model().objects.select_for_update().get(pk=author_id)
    proposal = get_object_or_404(Proposal.objects.select_for_update(), pk=pk)
    if proposal.purged_at:
        raise ProposalConflict(
            'El contenido fue suprimido por conservación; no se puede restaurar.'
        )
    previous = proposal.state
    allowed = {
        ProposalTransition.ACTION_PUBLISH: (Proposal.STATE_SUBMITTED,),
        ProposalTransition.ACTION_RETURN: (Proposal.STATE_SUBMITTED, Proposal.STATE_PUBLIC),
        ProposalTransition.ACTION_WITHDRAW: (Proposal.STATE_SUBMITTED, Proposal.STATE_PUBLIC),
    }
    if action not in allowed or previous not in allowed[action]:
        raise ProposalConflict('La acción no es compatible con el estado actual.')
    if issue_url is not None:
        proposal.github_issue_url = github_issue_url(issue_url)
    now = timezone.now()
    if action == ProposalTransition.ACTION_PUBLISH:
        if (
            proposal.author_id is None
            or not proposal.author.is_active
            or not proposal.consented_at
            or proposal.terms_version != settings.PUBLICATION_TERMS_VERSION
            or proposal.conduct_version != settings.PUBLICATION_CONDUCT_VERSION
        ):
            raise ProposalConflict('La publicación requiere autor activo y consentimiento vigente.')
        _content({}, proposal)
        proposal.state = Proposal.STATE_PUBLIC
        proposal.moderated_at = now
        proposal.published_at = now
    elif action == ProposalTransition.ACTION_RETURN:
        proposal.state = Proposal.STATE_DRAFT
        proposal.consented_at = None
        proposal.terms_version = ''
        proposal.conduct_version = ''
        proposal.moderated_at = None
        proposal.published_at = None
    else:
        proposal.state = Proposal.STATE_WITHDRAWN
        proposal.withdrawn_at = now
    _save(proposal)
    _record(proposal, actor, action, previous, reason)
    return proposal
