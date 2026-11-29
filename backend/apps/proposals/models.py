import uuid

from django.conf import settings
from django.db import models


class ProposalQuerySet(models.QuerySet):
    def public(self):
        return self.filter(
            state=Proposal.STATE_PUBLIC,
            published_at__isnull=False,
            moderated_at__isnull=False,
            consented_at__isnull=False,
        )


class Proposal(models.Model):
    KIND_SUGGESTION = 'suggestion'
    KIND_PROPOSAL = 'proposal'
    KIND_CHOICES = [(KIND_SUGGESTION, 'Sugerencia'), (KIND_PROPOSAL, 'Propuesta')]
    STATE_DRAFT = 'draft'
    STATE_SUBMITTED = 'submitted'
    STATE_PUBLIC = 'public'
    STATE_WITHDRAWN = 'withdrawn'
    STATE_CHOICES = [
        (STATE_DRAFT, 'Borrador privado'),
        (STATE_SUBMITTED, 'Enviado a revisión'),
        (STATE_PUBLIC, 'Público'),
        (STATE_WITHDRAWN, 'Retirado'),
    ]
    ACTIVE_STATES = (STATE_DRAFT, STATE_SUBMITTED, STATE_PUBLIC)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='proposals'
    )
    kind = models.CharField(max_length=16, choices=KIND_CHOICES)
    title = models.CharField(max_length=180)
    body = models.TextField(max_length=6000)
    links = models.JSONField(default=list, blank=True)
    state = models.CharField(max_length=16, choices=STATE_CHOICES, default=STATE_DRAFT)
    fingerprint = models.CharField(max_length=64, editable=False)
    terms_version = models.CharField(max_length=32, blank=True, editable=False)
    conduct_version = models.CharField(max_length=32, blank=True, editable=False)
    consented_at = models.DateTimeField(null=True, blank=True, editable=False)
    github_issue_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    submitted_at = models.DateTimeField(null=True, blank=True, editable=False)
    moderated_at = models.DateTimeField(null=True, blank=True, editable=False)
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    withdrawn_at = models.DateTimeField(null=True, blank=True, editable=False)
    purged_at = models.DateTimeField(null=True, blank=True, editable=False)

    objects = ProposalQuerySet.as_manager()

    class Meta:
        ordering = ('-updated_at', 'id')
        permissions = [('moderate_proposal', 'Puede moderar propuestas de Community')]
        indexes = [
            models.Index(fields=('state', '-published_at'), name='proposal_public_date_idx'),
            models.Index(fields=('author', 'state'), name='proposal_author_state_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=('author', 'fingerprint'),
                condition=models.Q(state__in=('draft', 'submitted', 'public')),
                name='unique_active_author_proposal',
            ),
        ]

    def __str__(self):
        return self.title or f'Propuesta retirada {self.pk}'


class ProposalTransition(models.Model):
    ACTION_SUBMIT = 'submit'
    ACTION_PUBLISH = 'publish'
    ACTION_RETURN = 'return_to_draft'
    ACTION_WITHDRAW = 'withdraw'
    ACTION_DISCARD = 'discard'
    ACTION_CHOICES = [
        (ACTION_SUBMIT, 'Enviar a revisión'),
        (ACTION_PUBLISH, 'Publicar'),
        (ACTION_RETURN, 'Devolver a borrador'),
        (ACTION_WITHDRAW, 'Retirar'),
        (ACTION_DISCARD, 'Descartar borrador'),
    ]

    proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE, related_name='transitions')
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+'
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    previous_state = models.CharField(max_length=16, choices=Proposal.STATE_CHOICES)
    new_state = models.CharField(max_length=16, choices=Proposal.STATE_CHOICES)
    reason = models.CharField(max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at', '-pk')
        indexes = [
            models.Index(
                fields=('actor', 'action', 'created_at'), name='proposal_submit_quota_idx'
            ),
        ]

    def __str__(self):
        return f'{self.proposal_id} · {self.previous_state} → {self.new_state}'
