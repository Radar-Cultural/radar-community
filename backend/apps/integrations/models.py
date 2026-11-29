import uuid

from django.conf import settings
from django.db import models


class SiteIntegration(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        'accounts.OrganizationProfile', on_delete=models.PROTECT, related_name='site_integrations'
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+'
    )
    name = models.CharField(max_length=120)
    domain = models.CharField(max_length=253)
    challenge = models.CharField(max_length=64, editable=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_exchange_at = models.DateTimeField(null=True, blank=True)
    last_result = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ('-created_at', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('organization', 'domain'), name='unique_org_site_domain'
            )
        ]

    def __str__(self):
        return f'{self.organization_id}: {self.domain}'


class SiteCredential(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    integration = models.ForeignKey(
        SiteIntegration, on_delete=models.PROTECT, related_name='credentials'
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+'
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    scopes = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'Credencial {self.pk}'


class EventBinding(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    integration = models.ForeignKey(
        SiteIntegration, on_delete=models.PROTECT, related_name='bindings'
    )
    origin_id = models.CharField(max_length=200)
    event = models.OneToOneField(
        'events.Event',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='site_binding',
    )
    canonical_id = models.UUIDField(null=True, blank=True, editable=False)
    source_revision = models.PositiveIntegerField(default=0)
    radar_revision = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('integration', 'origin_id'), name='unique_site_origin_event'
            )
        ]

    def __str__(self):
        return f'{self.integration_id}: {self.origin_id}'


class EventProposal(models.Model):
    STATE_CHOICES = [
        ('pending_review', 'Pendiente de revisión'),
        ('accepted', 'Aceptada'),
        ('rejected', 'Rechazada'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    binding = models.ForeignKey(EventBinding, on_delete=models.PROTECT, related_name='proposals')
    credential = models.ForeignKey(
        SiteCredential, on_delete=models.PROTECT, related_name='proposals'
    )
    revision = models.PositiveIntegerField()
    base_radar_revision = models.PositiveBigIntegerField(default=0)
    action = models.CharField(
        max_length=10, choices=[('upsert', 'Proponer'), ('withdraw', 'Retirar')]
    )
    payload = models.JSONField(default=dict)
    payload_hash = models.CharField(max_length=64, editable=False)
    terms_version = models.CharField(max_length=32)
    conduct_version = models.CharField(max_length=32)
    confirms_accuracy = models.BooleanField(default=False)
    confirms_rights = models.BooleanField(default=False)
    state = models.CharField(
        max_length=16, choices=STATE_CHOICES, default='pending_review', db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )
    review_note = models.CharField(max_length=1000, blank=True)

    class Meta:
        ordering = ('-created_at', 'id')
        permissions = [('review_eventproposal', 'Puede revisar propuestas de sitios')]
        constraints = [
            models.UniqueConstraint(
                fields=('binding', 'revision'), name='unique_site_proposal_revision'
            )
        ]

    def __str__(self):
        return f'Propuesta {self.pk}: {self.state}'


class SiteChange(models.Model):
    binding = models.ForeignKey(EventBinding, on_delete=models.PROTECT, related_name='changes')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('id',)

    def __str__(self):
        return f'Cambio {self.pk}'


class ExchangeLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    integration = models.ForeignKey(
        SiteIntegration, on_delete=models.PROTECT, related_name='exchanges'
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='+'
    )
    credential = models.ForeignKey(
        SiteCredential, on_delete=models.PROTECT, null=True, blank=True, related_name='exchanges'
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    operation = models.CharField(max_length=30)
    origin_id = models.CharField(max_length=200, blank=True)
    result = models.CharField(max_length=40)

    class Meta:
        ordering = ('-created_at', 'id')

    def __str__(self):
        return f'{self.operation}: {self.result}'
