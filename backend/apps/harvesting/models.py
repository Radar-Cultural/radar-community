import uuid

from django.conf import settings
from django.db import models


class Source(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=160)
    base_url = models.URLField(max_length=500)
    allowed_formats = models.JSONField(default=list)
    rights = models.JSONField(default=dict, blank=True)
    authorization = models.TextField(max_length=2000)
    time_zone = models.CharField(max_length=64, blank=True)
    publisher = models.ForeignKey(
        'accounts.OrganizationProfile',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='harvest_sources',
        help_text='Organización publicadora verificada; no reemplaza al organizador real.',
    )
    is_active = models.BooleanField(default=True)
    configuration_version = models.PositiveIntegerField(default=1, editable=False)
    configured_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('slug',)
        permissions = [('configure_source', 'Puede autorizar fuentes de recopilación')]

    def __str__(self):
        return self.slug


class Run(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name='runs')
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    format = models.CharField(max_length=20)
    file_sha256 = models.CharField(max_length=64)
    configuration_version = models.PositiveIntegerField()
    total = models.PositiveIntegerField(default=0)
    created = models.PositiveIntegerField(default=0)
    unchanged = models.PositiveIntegerField(default=0)
    quarantined = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ('-created_at', 'id')
        permissions = [('collect_source', 'Puede recopilar archivos de fuentes autorizadas')]

    def __str__(self):
        return str(self.id)


class Record(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name='records')
    external_id = models.CharField(max_length=500)
    canonical_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    event = models.OneToOneField(
        'events.Event',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='harvest_record',
    )
    latest_revision = models.PositiveIntegerField(default=0)
    latest_upstream_revision = models.PositiveBigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('source', 'external_id'), name='harvest_source_id_unique'
            )
        ]

    def __str__(self):
        return f'{self.source_id}: {self.external_id}'


class Revision(models.Model):
    STATE_CHOICES = [
        ('pending_review', 'Pendiente de revisión'),
        ('quarantined', 'En cuarentena'),
        ('accepted', 'Aceptada'),
        ('rejected', 'Rechazada'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    record = models.ForeignKey(Record, on_delete=models.PROTECT, related_name='revisions')
    run = models.ForeignKey(Run, on_delete=models.PROTECT, related_name='revisions')
    number = models.PositiveIntegerField()
    upstream_revision = models.PositiveBigIntegerField(null=True, blank=True)
    action = models.CharField(
        max_length=10, choices=[('upsert', 'Proponer'), ('withdraw', 'Retirar')]
    )
    payload = models.JSONField(default=dict)
    payload_sha256 = models.CharField(max_length=64)
    upstream_sha256 = models.CharField(max_length=64, blank=True)
    event_snapshot = models.CharField(max_length=64, blank=True)
    configuration_version = models.PositiveIntegerField()
    state = models.CharField(max_length=20, choices=STATE_CHOICES, db_index=True)
    errors = models.JSONField(default=list, blank=True)
    warnings = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=2000, blank=True)
    purged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-created_at', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('record', 'number'), name='harvest_record_revision_unique'
            )
        ]
        indexes = [
            models.Index(fields=('record', 'upstream_revision'), name='harvest_upstream_idx')
        ]
        permissions = [('review_revision', 'Puede revisar propuestas recopiladas')]

    def __str__(self):
        return f'{self.record_id}: {self.number}'
