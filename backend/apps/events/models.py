import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator, URLValidator
from django.db import connections, models, transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import OrganizationProfile
from apps.catalog.models import Audience, Category, Place
from apps.events.validators import (
    MAX_ADMISSION_NAME_LENGTH,
    MAX_ADMISSION_OPTIONS,
    validate_admission_price,
    validate_iana_time_zone,
)
from apps.events.write_protocol import serialized_catalog_write
from radar_api.identifiers import unique_slug


def lock_event_writes(using='default'):
    """All event writers take this lock before any event row lock on PostgreSQL."""
    connection = connections[using]
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(7200415)')


class EventQuerySet(models.QuerySet):
    def public(self):
        queryset = self.filter(
            publication_status=Event.PUBLICATION_PUBLISHED,
            visibility_status=Event.VISIBILITY_PUBLIC,
            published_at__isnull=False,
        )

        # The hierarchy is at most four levels. Every ancestor must be public;
        # withdrawing a series immediately removes its descendants everywhere.
        for level in range(1, 4):
            prefix = 'parent__' * level
            queryset = queryset.filter(
                Q(**{prefix[:-2] + '__isnull': True})
                | Q(
                    **{
                        prefix + 'publication_status': Event.PUBLICATION_PUBLISHED,
                        prefix + 'visibility_status': Event.VISIBILITY_PUBLIC,
                        prefix + 'published_at__isnull': False,
                    }
                )
            )
        return queryset


class CreativeWork(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    description = models.TextField(max_length=5000, blank=True)
    source_url = models.URLField()
    is_public = models.BooleanField(default=False)

    def __str__(self):
        return self.title

    @serialized_catalog_write
    def save(self, *args, **kwargs):
        return super().save(*args, **kwargs)


class Performer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    schema_type = models.CharField(
        max_length=24,
        default='Person',
        choices=[('Person', 'Artista'), ('PerformingGroup', 'Agrupación artística')],
    )
    source_url = models.URLField()
    is_public = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    @serialized_catalog_write
    def save(self, *args, **kwargs):
        return super().save(*args, **kwargs)


class Event(models.Model):
    STATUS_SCHEDULED = 'EventScheduled'
    STATUS_CANCELLED = 'EventCancelled'
    STATUS_POSTPONED = 'EventPostponed'
    STATUS_RESCHEDULED = 'EventRescheduled'
    STATUS_CHOICES = [
        (STATUS_SCHEDULED, 'Programado'),
        (STATUS_CANCELLED, 'Cancelado'),
        (STATUS_POSTPONED, 'Pospuesto'),
        (STATUS_RESCHEDULED, 'Reprogramado'),
    ]

    ATTENDANCE_OFFLINE = 'OfflineEventAttendanceMode'
    ATTENDANCE_ONLINE = 'OnlineEventAttendanceMode'
    ATTENDANCE_MIXED = 'MixedEventAttendanceMode'
    ATTENDANCE_CHOICES = [
        (ATTENDANCE_OFFLINE, 'Presencial'),
        (ATTENDANCE_ONLINE, 'En línea'),
        (ATTENDANCE_MIXED, 'Híbrido'),
    ]

    PUBLICATION_DRAFT = 'draft'
    PUBLICATION_REVIEW = 'in_review'
    PUBLICATION_PUBLISHED = 'published'
    PUBLICATION_ARCHIVED = 'archived'
    PUBLICATION_CHOICES = [
        (PUBLICATION_DRAFT, 'Borrador'),
        (PUBLICATION_REVIEW, 'En revisión'),
        (PUBLICATION_PUBLISHED, 'Publicado'),
        (PUBLICATION_ARCHIVED, 'Archivado'),
    ]

    VISIBILITY_PUBLIC = 'public'
    VISIBILITY_HIDDEN = 'hidden'
    VISIBILITY_REMOVED = 'removed'
    VISIBILITY_CHOICES = [
        (VISIBILITY_PUBLIC, 'Visible públicamente'),
        (VISIBILITY_HIDDEN, 'Oculto de la agenda'),
        (VISIBILITY_REMOVED, 'Retirado por moderación'),
    ]

    ADMISSION_FREE = 'free'
    ADMISSION_PAID = 'paid'
    ADMISSION_CHOICES = [
        (ADMISSION_FREE, 'Entrada gratuita'),
        (ADMISSION_PAID, 'Entrada con costo'),
    ]

    CONTRIBUTION_ORGANIZER = 'organizer'
    CONTRIBUTION_PUBLIC_SOURCE = 'public_source'
    CONTRIBUTION_CHOICES = [
        (CONTRIBUTION_ORGANIZER, 'Organiza el evento'),
        (CONTRIBUTION_PUBLIC_SOURCE, 'Aporta información pública'),
    ]

    DESCRIPTION_CC0 = 'CC0-1.0'
    DESCRIPTION_PERMISSION = 'permission-recorded'
    DESCRIPTION_LICENSE_CHOICES = [
        (DESCRIPTION_CC0, 'CC0 1.0 Universal'),
        (DESCRIPTION_PERMISSION, 'Permiso registrado'),
    ]

    IMAGE_CC0 = 'CC0-1.0'
    IMAGE_CC_BY = 'CC-BY-4.0'
    IMAGE_CC_BY_SA = 'CC-BY-SA-4.0'
    IMAGE_ALL_RIGHTS = 'all-rights-reserved'
    IMAGE_LICENSE_CHOICES = [
        (IMAGE_CC0, 'CC0 1.0 Universal'),
        (IMAGE_CC_BY, 'CC BY 4.0'),
        (IMAGE_CC_BY_SA, 'CC BY-SA 4.0'),
        (IMAGE_ALL_RIGHTS, 'Todos los derechos reservados'),
    ]

    KIND_OCCURRENCE = 'occurrence'
    KIND_SERIES = 'series'
    KIND_FESTIVAL = 'festival'
    KIND_CHOICES = [
        (KIND_OCCURRENCE, 'Función'),
        (KIND_SERIES, 'Serie o producción'),
        (KIND_FESTIVAL, 'Festival o edición'),
    ]

    event_kind = models.CharField(max_length=16, choices=KIND_CHOICES, default=KIND_OCCURRENCE)
    parent = models.ForeignKey(
        'self', on_delete=models.PROTECT, null=True, blank=True, related_name='children'
    )
    work = models.ForeignKey(
        CreativeWork, on_delete=models.PROTECT, null=True, blank=True, related_name='events'
    )
    performers = models.ManyToManyField(Performer, related_name='events', blank=True)
    accessibility = models.TextField(max_length=2000, blank=True)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    title = models.CharField(max_length=255)
    summary = models.CharField(max_length=500)
    description = models.TextField(max_length=10_000)
    language_code = models.CharField(
        max_length=35,
        blank=True,
        validators=[
            RegexValidator(
                regex=r'^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$',
                message='Usa una etiqueta de idioma como es-MX, en-US o zh-Hant-TW.',
            )
        ],
        help_text='Idioma principal verificado del contenido; puede quedar vacío.',
    )
    time_zone = models.CharField(
        max_length=64,
        blank=True,
        validators=[validate_iana_time_zone],
        help_text='Zona IANA verificada del horario. Obligatoria para publicar eventos nuevos.',
    )
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    event_status = models.CharField(max_length=50, choices=STATUS_CHOICES, default=STATUS_SCHEDULED)
    attendance_mode = models.CharField(
        max_length=50,
        choices=ATTENDANCE_CHOICES,
        default=ATTENDANCE_OFFLINE,
    )
    publication_status = models.CharField(
        max_length=16,
        choices=PUBLICATION_CHOICES,
        default=PUBLICATION_DRAFT,
        db_index=True,
    )
    visibility_status = models.CharField(
        max_length=16,
        choices=VISIBILITY_CHOICES,
        default=VISIBILITY_PUBLIC,
        db_index=True,
    )
    place = models.ForeignKey(
        Place,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='events',
    )
    location_details = models.CharField(max_length=500, blank=True)
    online_url = models.URLField(blank=True)
    organizer = models.ForeignKey(
        OrganizationProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='events',
    )
    publisher = models.ForeignKey(
        OrganizationProfile,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='published_catalog_events',
    )
    external_organizer_name = models.CharField(max_length=255, blank=True)
    contribution_role = models.CharField(
        max_length=20,
        choices=CONTRIBUTION_CHOICES,
        default=CONTRIBUTION_ORGANIZER,
    )
    source_url = models.URLField(
        help_text='Fuente pública u oficial que permite verificar la información.',
    )
    admission_type = models.CharField(
        max_length=8,
        choices=ADMISSION_CHOICES,
        default=ADMISSION_FREE,
    )
    admission_options = models.JSONField(default=list, blank=True)
    links = models.JSONField(default=list, blank=True)
    image_url = models.URLField(blank=True)
    image_license = models.CharField(
        max_length=32,
        choices=IMAGE_LICENSE_CHOICES,
        default=IMAGE_ALL_RIGHTS,
    )
    image_credit = models.CharField(max_length=255, blank=True)
    image_source_url = models.URLField(blank=True)
    include_image_in_open_data = models.BooleanField(default=False)
    categories = models.ManyToManyField(Category, related_name='events')
    audiences = models.ManyToManyField(Audience, related_name='events', blank=True)
    description_license = models.CharField(
        max_length=32,
        choices=DESCRIPTION_LICENSE_CHOICES,
        default=DESCRIPTION_CC0,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_events',
    )
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='published_events',
    )
    published_at = models.DateTimeField(null=True, blank=True, editable=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    objects = EventQuerySet.as_manager()

    class Meta:
        ordering = ('starts_at', 'title')
        indexes = [
            models.Index(
                fields=('publication_status', 'visibility_status', 'starts_at'),
                name='event_public_start_idx',
            ),
            models.Index(fields=('event_status', 'starts_at'), name='event_status_start_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(parent=models.F('pk')), name='event_not_own_parent'
            ),
        ]
        permissions = [
            ('review_event', 'Puede revisar eventos'),
            ('publish_event', 'Puede publicar eventos'),
        ]

    def __str__(self):
        return self.title

    @transaction.atomic
    def save(self, *args, **kwargs):
        # Serialize hierarchy changes on PostgreSQL, including concurrent A→B/B→A.
        # SQLite already serializes writers; direct SQL/bulk updates are unsupported.
        lock_event_writes()
        # A form may hold a parent loaded before another hierarchy write committed.
        # Read ancestors again under the lock instead of trusting that relation cache.
        self._state.fields_cache.pop('parent', None)
        self.validate_hierarchy()
        previous = None
        if not self._state.adding:
            previous = Event.objects.filter(pk=self.pk).values('starts_at').first()
        if not self.slug:
            self.slug = unique_slug(
                Event,
                value=self.title,
                pk=self.pk,
                prefix='evento',
                max_length=self._meta.get_field('slug').max_length,
            )
        if self.publication_status == self.PUBLICATION_PUBLISHED and not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)
        fields = kwargs.get('update_fields')
        if (
            previous
            and previous['starts_at'] != self.starts_at
            and (fields is None or 'starts_at' in fields)
        ):
            EventDateChange.objects.create(
                event=self, previous_start=previous['starts_at'], new_start=self.starts_at
            )

    def validate_hierarchy(self):
        seen = {self.pk}
        ancestor = self.parent if self.parent_id else None
        depth = 1
        while ancestor:
            if ancestor.pk in seen:
                raise ValidationError({'parent': 'La jerarquía no puede tener ciclos.'})
            seen.add(ancestor.pk)
            depth += 1
            if depth > 4:
                raise ValidationError({'parent': 'La jerarquía admite como máximo cuatro niveles.'})
            if ancestor.event_kind == self.KIND_OCCURRENCE:
                raise ValidationError(
                    {'parent': 'Una función no agrupa otras funciones; usa una serie.'}
                )
            ancestor = ancestor.parent if ancestor.parent_id else None
        # Moving an existing subtree must also respect the depth limit.
        frontier = [self.pk] if not self._state.adding else []
        for _ in range(4):
            frontier = (
                list(Event.objects.filter(parent_id__in=frontier).values_list('pk', flat=True))
                if frontier
                else []
            )
            if not frontier:
                break
            depth += 1
            if depth > 4:
                raise ValidationError({'parent': 'Los descendientes superarían cuatro niveles.'})
        if self.event_kind == self.KIND_OCCURRENCE and self.children.exists():
            raise ValidationError(
                {'event_kind': 'Una agrupación con funciones no puede ser función.'}
            )

    def clean(self):
        self.validate_hierarchy()
        errors = {}
        if self.publication_status == self.PUBLICATION_PUBLISHED and not self.time_zone:
            errors['time_zone'] = 'Indica la zona horaria verificada antes de publicar.'
        if self.ends_at and self.ends_at < self.starts_at:
            errors['ends_at'] = 'La fecha de término no puede ser anterior al inicio.'
        if (
            self.event_kind == self.KIND_OCCURRENCE
            and self.attendance_mode in (self.ATTENDANCE_OFFLINE, self.ATTENDANCE_MIXED)
            and not self.place
        ):
            errors['place'] = 'Los eventos presenciales o híbridos requieren un lugar.'
        if (
            self.event_kind == self.KIND_OCCURRENCE
            and self.attendance_mode in (self.ATTENDANCE_ONLINE, self.ATTENDANCE_MIXED)
            and not self.online_url
        ):
            errors['online_url'] = 'Los eventos en línea o híbridos requieren un enlace.'
        if self.admission_type == self.ADMISSION_FREE and self.admission_options:
            errors['admission_options'] = 'Un evento gratuito no debe declarar opciones de cobro.'
        if self.admission_type == self.ADMISSION_PAID:
            option_errors = self._validate_admission_options()
            if option_errors:
                errors['admission_options'] = option_errors
        link_errors = self._validate_links()
        if link_errors:
            errors['links'] = link_errors
        if not self.organizer and not self.external_organizer_name.strip():
            errors['external_organizer_name'] = (
                'Indica una organización o el nombre público responsable.'
            )
        if self.include_image_in_open_data:
            if not self.image_url:
                errors['image_url'] = 'Indica la URL de la imagen que se publicará.'
            if not self.image_credit.strip():
                errors['image_credit'] = 'El crédito es obligatorio para publicar la imagen.'
            if not self.image_source_url:
                errors['image_source_url'] = 'Indica la fuente original de la imagen.'
            if self.image_license == self.IMAGE_ALL_RIGHTS:
                errors['image_license'] = (
                    'Una imagen con todos los derechos reservados no puede abrirse en la API.'
                )
        if errors:
            raise ValidationError(errors)

    def _validate_admission_options(self):
        if not isinstance(self.admission_options, list) or not self.admission_options:
            return 'Un evento con costo requiere al menos una opción de entrada.'
        if len(self.admission_options) > MAX_ADMISSION_OPTIONS:
            return 'Usa hasta veinte opciones de entrada.'
        validator = URLValidator()
        normalized = []
        for index, option in enumerate(self.admission_options, start=1):
            if not isinstance(option, dict):
                return f'La opción {index} debe ser un objeto.'
            raw_name = option.get('name', '')
            if not isinstance(raw_name, str) or len(raw_name) > MAX_ADMISSION_NAME_LENGTH:
                return f'La opción {index} requiere un nombre de hasta 160 caracteres.'
            name = raw_name.strip()
            currency = str(option.get('price_currency', '')).strip().upper()
            try:
                price = validate_admission_price(option.get('price', ''))
            except ValidationError as error:
                return f'La opción {index}: {error.messages[0]}'
            if not name:
                return f'La opción {index} requiere nombre.'
            if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
                return f'La opción {index} requiere una moneda de tres letras ASCII.'
            purchase_url = str(option.get('url', '')).strip()
            if purchase_url:
                try:
                    validator(purchase_url)
                except ValidationError:
                    return f'La opción {index} contiene una URL de compra inválida.'
            normalized_option = {
                'name': name,
                'price': format(price, 'f'),
                'price_currency': currency,
            }
            if purchase_url:
                normalized_option['url'] = purchase_url
            availability = option.get('availability', '')
            if availability:
                if availability not in {
                    'InStock',
                    'SoldOut',
                    'PreOrder',
                    'LimitedAvailability',
                    'OnlineOnly',
                    'OfflineOnly',
                }:
                    return f'La opción {index} requiere una disponibilidad Schema.org válida.'
                normalized_option['availability'] = availability
            normalized.append(normalized_option)
        self.admission_options = normalized
        return ''

    def _validate_links(self):
        if not isinstance(self.links, list):
            return 'Los enlaces deben enviarse como una lista.'
        validator = URLValidator()
        normalized = []
        for index, link in enumerate(self.links, start=1):
            if not isinstance(link, dict):
                return f'El enlace {index} debe ser un objeto.'
            label = str(link.get('label', '')).strip()
            url = str(link.get('url', '')).strip()
            if not label or not url:
                return f'El enlace {index} requiere etiqueta y URL.'
            try:
                validator(url)
            except ValidationError:
                return f'El enlace {index} contiene una URL inválida.'
            normalized.append({'label': label, 'url': url})
        self.links = normalized
        return ''

    @property
    def organizer_name(self):
        if self.organizer_id:
            return self.organizer.official_name
        return self.external_organizer_name


class EventScheduleItem(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='schedule_items')
    title = models.CharField(max_length=255)
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    position = models.PositiveSmallIntegerField(default=0)
    place = models.ForeignKey(
        Place,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='schedule_items',
        verbose_name='sede propia de la función',
    )
    place_source_url = models.URLField(
        max_length=500,
        blank=True,
        verbose_name='fuente de la sede verificada',
        help_text='Fuente revisada que confirma esta sala y sus datos; no heredar los del padre.',
    )
    place_verified_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ('starts_at', 'position', 'pk')
        constraints = [
            models.UniqueConstraint(
                fields=('event', 'position'),
                name='unique_event_schedule_position',
            ),
        ]

    def __str__(self):
        return f'{self.event}: {self.title}'

    @serialized_catalog_write
    def save(self, *args, **kwargs):
        using = kwargs.get('using') or self._state.db or 'default'
        if (
            getattr(self, '_verified_place_id', None) == self.place_id
            and self.place_id
            and kwargs.get('update_fields') is not None
        ):
            kwargs['update_fields'] = set(kwargs['update_fields']) | {
                'place',
                'place_source_url',
                'place_verified_at',
            }
        previous = (
            type(self)
            .objects.using(using)
            .select_for_update()
            .filter(pk=self.pk)
            .values_list('place_id', flat=True)
            .first()
            if self.pk and not self._state.adding
            else None
        )
        if (
            not self._state.adding
            and previous != self.place_id
            and getattr(self, '_verified_place_id', None) != self.place_id
        ):
            self.place_verified_at = None
            self.place_source_url = ''
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {
                    'place_verified_at',
                    'place_source_url',
                }
        result = super().save(*args, **kwargs)
        self.__dict__.pop('_verified_place_id', None)
        return result

    def verify_place(self, source_url):
        """An editorial acknowledgement, never an automatic lookup or inherited venue."""
        if (
            not self.place_id
            or not self.place.updated_at
            or not self.place.is_active
            or self.place.kind == Place.KIND_ONLINE
        ):
            raise ValidationError(
                {'place': 'Selecciona una sede física activa antes de verificarla.'}
            )
        source_url = str(source_url or '').strip()
        URLValidator(schemes=['https', 'http'])(source_url)
        if len(source_url) > 500:
            raise ValidationError(
                {'place_source_url': 'La fuente no puede superar 500 caracteres.'}
            )
        self.place_source_url = source_url
        self.place_verified_at = timezone.now()
        self._verified_place_id = self.place_id

    @property
    def has_verified_place(self):
        return bool(
            self.place_id
            and self.place_source_url
            and self.place_verified_at
            and self.place.is_active
            and self.place.kind != Place.KIND_ONLINE
            and self.place.updated_at <= self.place_verified_at <= timezone.now()
        )

    @property
    def structured_data_warnings(self):
        if not self.has_verified_place:
            return ['google_location_unverified']
        if not self.place.address.strip():
            return ['google_location_address_missing']
        return []

    def clean(self):
        errors = {}
        if (self.place_source_url or self.place_verified_at) and not self.place_id:
            errors['place'] = 'La verificación requiere una sede propia.'
        if self.place_verified_at and not self.place_source_url:
            errors['place_source_url'] = 'La verificación requiere una fuente revisada.'
        if self.ends_at and self.ends_at < self.starts_at:
            errors['ends_at'] = 'El término no puede ser anterior al inicio.'
        if self.event_id and self.starts_at < self.event.starts_at:
            errors['starts_at'] = 'La actividad no puede iniciar antes que el evento.'
        if self.event_id and self.event.ends_at:
            if self.starts_at > self.event.ends_at:
                errors['starts_at'] = 'La actividad no puede iniciar después que el evento.'
            if self.ends_at and self.ends_at > self.event.ends_at:
                errors['ends_at'] = 'La actividad no puede terminar después que el evento.'
        if errors:
            raise ValidationError(errors)


class EventContributor(models.Model):
    ROLE_EDITOR = 'editor'
    ROLE_REVIEWER = 'reviewer'
    ROLE_CHOICES = [
        (ROLE_EDITOR, 'Puede editar'),
        (ROLE_REVIEWER, 'Puede revisar'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='contributors')
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='event_contributions',
    )
    role = models.CharField(max_length=12, choices=ROLE_CHOICES, default=ROLE_EDITOR)
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='event_invitations_sent',
    )
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('event', 'user'), name='unique_event_contributor'),
        ]

    def __str__(self):
        return f'{self.user} · {self.event} · {self.get_role_display()}'


class PublicationAcceptance(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='acceptances')
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='publication_acceptances',
    )
    terms_version = models.CharField(max_length=32)
    conduct_version = models.CharField(max_length=32)
    description_license = models.CharField(max_length=32, choices=Event.DESCRIPTION_LICENSE_CHOICES)
    confirms_accuracy = models.BooleanField(default=False)
    confirms_rights = models.BooleanField(default=False)
    accepted_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ('-accepted_at',)

    def __str__(self):
        return f'{self.event} · {self.terms_version}'


class EventPublicationDecision(models.Model):
    event = models.ForeignKey(
        Event,
        on_delete=models.PROTECT,
        related_name='publication_decisions',
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='event_publication_decisions',
    )
    previous_status = models.CharField(max_length=16, choices=Event.PUBLICATION_CHOICES)
    new_status = models.CharField(max_length=16, choices=Event.PUBLICATION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ('-created_at', '-pk')

    def __str__(self):
        return f'{self.event} · {self.previous_status} → {self.new_status}'


class EventDateChange(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='date_changes')
    previous_start = models.DateTimeField()
    new_start = models.DateTimeField()
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('changed_at', 'pk')

    def __str__(self):
        return f'{self.event_id}: {self.previous_start} → {self.new_start}'
