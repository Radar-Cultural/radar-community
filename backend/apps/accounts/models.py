import hashlib
import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models, transaction
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.crypto import constant_time_compare

from apps.events.write_protocol import serialized_catalog_write
from radar_api.identifiers import unique_slug


class User(AbstractUser):
    ACCOUNT_PERSON = 'person'
    ACCOUNT_ORGANIZATION = 'organization'
    ACCOUNT_TYPE_CHOICES = [
        (ACCOUNT_PERSON, 'Persona'),
        (ACCOUNT_ORGANIZATION, 'Organización'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField('correo electrónico', unique=True)
    account_type = models.CharField(
        'tipo de cuenta',
        max_length=20,
        choices=ACCOUNT_TYPE_CHOICES,
        default=ACCOUNT_PERSON,
        db_index=True,
    )
    public_name = models.CharField('nombre público', max_length=150, blank=True)
    bio = models.TextField('presentación pública', max_length=2000, blank=True)
    is_organizer = models.BooleanField('puede publicar eventos', default=False, db_index=True)
    organizer_enabled_at = models.DateTimeField(null=True, blank=True, editable=False)
    terms_version = models.CharField(max_length=32, blank=True)
    privacy_version = models.CharField(max_length=32, blank=True)
    privacy_acknowledged_at = models.DateTimeField(null=True, blank=True, editable=False)
    terms_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)

    email_verified_at = models.DateTimeField(null=True, blank=True, editable=False)
    verified_email_digest = models.CharField(max_length=64, blank=True, editable=False)

    REQUIRED_FIELDS = ['email']

    class Meta:
        verbose_name = 'persona usuaria'
        verbose_name_plural = 'personas usuarias'
        constraints = [
            models.UniqueConstraint(Lower('username'), name='user_username_case_unique'),
            models.UniqueConstraint(Lower('email'), name='user_email_case_unique'),
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().casefold()
        if self.is_organizer and not self.organizer_enabled_at:
            self.organizer_enabled_at = timezone.now()
        fields = kwargs.get('update_fields')
        if self._state.adding or (fields is not None and 'email' not in fields):
            return super().save(*args, **kwargs)
        with transaction.atomic():
            previous = (
                type(self)
                .objects.select_for_update()
                .filter(pk=self.pk)
                .values_list('email', flat=True)
                .first()
            )
            changed = previous is not None and previous != self.email
            if changed:
                self.email_verified_at = None
                self.verified_email_digest = ''
                if fields is not None:
                    kwargs['update_fields'] = set(fields) | {
                        'email_verified_at',
                        'verified_email_digest',
                    }
            super().save(*args, **kwargs)
            if changed:
                from .services.account_security import invalidate_challenges

                invalidate_challenges(self)

    @property
    def email_verified(self):
        digest = hashlib.sha256(self.email.strip().casefold().encode()).hexdigest()
        return bool(
            self.email_verified_at and constant_time_compare(self.verified_email_digest, digest)
        )

    @property
    def display_name(self):
        return self.public_name.strip() or self.get_full_name().strip() or self.username


class OrganizationProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='organization_profile',
        limit_choices_to={'account_type': User.ACCOUNT_ORGANIZATION},
    )
    official_name = models.CharField('nombre oficial', max_length=255, unique=True)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    description = models.TextField(max_length=5000, blank=True)
    website = models.URLField(blank=True)
    wikidata_id = models.CharField(max_length=32, blank=True)
    same_as = models.URLField(blank=True)
    contact_email = models.EmailField()
    is_verified = models.BooleanField(default=False, db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True, editable=False)
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_organizations',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('official_name',)
        verbose_name = 'organización'
        verbose_name_plural = 'organizaciones'
        permissions = [('verify_organization', 'Puede verificar organizaciones')]

    def __str__(self):
        return self.official_name

    @serialized_catalog_write
    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(
                OrganizationProfile,
                value=self.official_name,
                pk=self.pk,
                prefix='organizacion',
                max_length=self._meta.get_field('slug').max_length,
            )
        if self.is_verified and not self.verified_at:
            self.verified_at = timezone.now()
        super().save(*args, **kwargs)

    @property
    def authority_urls(self):
        from apps.catalog.services.wikidata import verified_urls

        return verified_urls(self)


class DiscoveryPreferences(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='discovery_preferences'
    )
    enabled = models.BooleanField(default=False)
    categories = models.ManyToManyField('catalog.Category', blank=True)
    places = models.ManyToManyField('catalog.Place', blank=True)
    attendance_modes = models.JSONField(default=list, blank=True)
    languages = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Preferencias privadas de {self.user_id}'


class DiscoverySnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name='+'
    )
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)

    def __str__(self):
        return f'Recorrido temporal {self.pk}'


class OrganizationMembership(models.Model):
    ROLE_CHOICES = [('editor', 'Miembro editor'), ('admin', 'Administrador del equipo')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.CASCADE, related_name='memberships'
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='organization_memberships'
    )
    role = models.CharField(max_length=12, choices=ROLE_CHOICES, default='editor')
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('organization', 'user'), name='unique_organization_member'
            )
        ]

    def __str__(self):
        return f'{self.organization} · {self.user_id} · {self.role}'

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.user_id and self.organization_id:
            if (
                self.user.account_type != User.ACCOUNT_PERSON
                and self.organization.user_id != self.user_id
            ):
                raise ValidationError(
                    'El equipo requiere cuentas personales; '
                    'sólo se conserva el ancla heredada de esa organización.'
                )
        previous = type(self).objects.filter(pk=self.pk).first()
        if previous and (
            previous.organization_id != self.organization_id or previous.user_id != self.user_id
        ):
            raise ValidationError('No reasignes una membresía; revócala y crea otra.')
        if (
            previous
            and previous.is_active
            and previous.role == 'admin'
            and (not self.is_active or self.role != 'admin')
        ):
            if (
                not type(self)
                .objects.filter(
                    organization_id=previous.organization_id,
                    role='admin',
                    is_active=True,
                    user__is_active=True,
                )
                .exclude(pk=self.pk)
                .exists()
            ):
                raise ValidationError(
                    'Transfiere la responsabilidad antes de retirar al último administrador.'
                )


class OrganizationInvitation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.CASCADE, related_name='team_invitations'
    )
    email = models.EmailField()
    role = models.CharField(max_length=12, choices=OrganizationMembership.ROLE_CHOICES)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    invited_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='+')
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.organization_id} · invitación {self.pk}'


class OrganizationAudit(models.Model):
    organization = models.ForeignKey(
        OrganizationProfile, on_delete=models.PROTECT, related_name='team_audit'
    )
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='+')
    action = models.CharField(max_length=32)
    subject_id = models.UUIDField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.organization_id} · {self.action} · {self.created_at}'


class EmailDeliveryBase(models.Model):
    """Shared delivery state; concrete tables remain independent and private."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    state = models.CharField(
        max_length=12,
        choices=[(v, v) for v in ('queued', 'processing', 'accepted', 'failed', 'cancelled')],
        default='queued',
    )
    encrypted_payload = models.TextField(editable=False)
    attempts = models.PositiveSmallIntegerField(default=0)
    first_attempt_at = models.DateTimeField(null=True, editable=False)
    next_attempt_at = models.DateTimeField(default=timezone.now, db_index=True)
    lease_until = models.DateTimeField(null=True, editable=False)
    lease_id = models.UUIDField(null=True, editable=False)
    provider_id = models.CharField(max_length=64, blank=True, editable=False)
    error_code = models.CharField(max_length=32, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, editable=False)

    class Meta:
        abstract = True

    def __str__(self):
        return f'{self.pk} · {self.state}'


class InvitationDelivery(EmailDeliveryBase):
    invitation = models.OneToOneField(
        OrganizationInvitation, on_delete=models.CASCADE, related_name='delivery'
    )

    class Meta:
        indexes = [
            models.Index(fields=['state', 'next_attempt_at'], name='invitation_delivery_due')
        ]


class MailDailyBudget(models.Model):
    day = models.DateField(primary_key=True)
    reserved = models.PositiveIntegerField(default=0)

    def __str__(self):
        return str(self.day)


class AccountChallenge(models.Model):
    PURPOSE_CHOICES = [('verify', 'verify'), ('reset', 'reset')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User, null=True, on_delete=models.CASCADE, related_name='security_challenges'
    )
    purpose = models.CharField(max_length=8, choices=PURPOSE_CHOICES)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    email_fingerprint = models.CharField(max_length=64, editable=False)
    credential_fingerprint = models.CharField(max_length=64, editable=False)
    language = models.CharField(max_length=2, default='es')
    expires_at = models.DateTimeField(db_index=True)
    consumed_at = models.DateTimeField(null=True, editable=False)
    revoked_at = models.DateTimeField(null=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.pk} · {self.purpose}'


class AccountDelivery(EmailDeliveryBase):
    challenge = models.ForeignKey(
        AccountChallenge, on_delete=models.CASCADE, related_name='deliveries'
    )
    kind = models.CharField(
        max_length=24,
        choices=[('link', 'link'), ('password_changed', 'password_changed')],
        default='link',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['challenge', 'kind'], name='one_account_challenge_mail_kind'
            )
        ]
        indexes = [models.Index(fields=['state', 'next_attempt_at'], name='account_delivery_due')]


class AccountSecurityQuota(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    used = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)

    def __str__(self):
        return 'Account mail quota'


class OrganizationRequest(models.Model):
    KIND_CHOICES = [('create', 'Alta'), ('claim', 'Acceso inicial')]
    STATE_CHOICES = [
        (v, v)
        for v in ('draft', 'submitted', 'approved', 'rejected', 'withdrawn', 'expired', 'purged')
    ]
    ACTIVE_STATES = ('draft', 'submitted')
    TERMINAL_STATES = ('approved', 'rejected', 'withdrawn', 'expired')
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requester = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='organization_requests'
    )
    organization = models.ForeignKey(
        OrganizationProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='access_requests',
    )
    kind = models.CharField(max_length=8, choices=KIND_CHOICES)
    state = models.CharField(max_length=12, choices=STATE_CHOICES, default='draft', db_index=True)
    name = models.CharField(max_length=255, blank=True)
    description = models.TextField(max_length=5000, blank=True)
    website = models.URLField(max_length=200, blank=True)
    affiliation = models.TextField(max_length=2000, blank=True)
    evidence_urls = models.JSONField(default=list, blank=True)
    fingerprint = models.CharField(max_length=64, editable=False, blank=True)
    email_stamp = models.CharField(max_length=64, editable=False, blank=True)
    credential_stamp = models.CharField(max_length=64, editable=False, blank=True)
    accuracy_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)
    authority_accepted_at = models.DateTimeField(null=True, blank=True, editable=False)
    terms_version = models.CharField(max_length=32, blank=True, editable=False)
    privacy_version = models.CharField(max_length=32, blank=True, editable=False)
    submitted_at = models.DateTimeField(null=True, blank=True, editable=False)
    expires_at = models.DateTimeField(null=True, blank=True, editable=False, db_index=True)
    closed_at = models.DateTimeField(null=True, blank=True, editable=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        permissions = [('review_organizationrequest', 'Puede revisar solicitudes de organización')]
        constraints = [
            models.UniqueConstraint(
                fields=('requester', 'fingerprint'),
                condition=models.Q(state__in=('draft', 'submitted')),
                name='unique_active_org_request',
            )
        ]

    def __str__(self):
        return f'{self.pk} · {self.state}'


class OrganizationRequestDecision(models.Model):
    request = models.OneToOneField(
        OrganizationRequest, on_delete=models.CASCADE, related_name='decision'
    )
    reviewer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='+')
    decision = models.CharField(
        max_length=8, choices=[('approved', 'Aprobada'), ('rejected', 'Rechazada')]
    )
    feedback = models.TextField(max_length=1000)
    method = models.CharField(
        max_length=24,
        blank=True,
        choices=[
            ('public_sources', 'Fuentes oficiales y control de cuenta'),
            ('direct_confirmation', 'Confirmación directa de identidad y representación'),
        ],
    )
    internal_note = models.TextField(max_length=2000, blank=True)
    sources = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.request_id} · {self.decision}'

    def save(self, *args, **kwargs):
        if not self._state.adding:
            from django.core.exceptions import ValidationError

            raise ValidationError('Una decisión registrada no se modifica.')
        return super().save(*args, **kwargs)
