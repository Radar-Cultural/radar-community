from rest_framework import serializers
from rest_framework.reverse import reverse

from apps.accounts.models import OrganizationProfile
from apps.accounts.public_organizations import public_website
from apps.catalog.models import Audience, Category, Place
from apps.catalog.services.wikidata import verified_urls
from apps.events.models import CreativeWork, Event, EventScheduleItem
from apps.events.services.public_fields import public_admission_options, public_links
from apps.events.services.public_query import public_performers
from apps.events.services.semantic import license_url


class CategorySerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Category
        fields = ('id', 'name', 'slug', 'description')


class AudienceSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Audience
        fields = ('id', 'name', 'slug', 'description')


class PlaceSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)
    same_as = serializers.CharField(source='authority_url', read_only=True, allow_blank=True)

    class Meta:
        model = Place
        fields = (
            'id',
            'name',
            'slug',
            'kind',
            'address',
            'locality',
            'region',
            'country_code',
            'latitude',
            'longitude',
            'same_as',
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['same_as'] = data['same_as'] or None
        return data


class OrganizationSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='official_name', read_only=True)
    same_as = serializers.ListField(source='authority_urls', read_only=True)
    verified = serializers.BooleanField(source='is_verified', read_only=True)
    public_url = serializers.SerializerMethodField()
    events_url = serializers.SerializerMethodField()
    schema_url = serializers.SerializerMethodField()

    def get_public_url(self, obj):
        return reverse(
            'public-organization-page',
            kwargs={'slug': obj.slug},
            request=self.context.get('request'),
        )

    def get_events_url(self, obj):
        return reverse(
            'organization-events', kwargs={'slug': obj.slug}, request=self.context.get('request')
        )

    def get_schema_url(self, obj):
        return reverse(
            'organization-schema', kwargs={'slug': obj.slug}, request=self.context.get('request')
        )

    class Meta:
        model = OrganizationProfile
        fields = (
            'id',
            'name',
            'slug',
            'description',
            'website',
            'same_as',
            'verified',
            'public_url',
            'events_url',
            'schema_url',
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['website'] = public_website(data['website'])
        return data


class EventScheduleItemSerializer(serializers.ModelSerializer):
    place = serializers.SerializerMethodField()
    structured_data_warnings = serializers.ListField(child=serializers.CharField(), read_only=True)

    def get_place(self, obj):
        return (
            PlaceSerializer(obj.place, context=self.context).data
            if obj.has_verified_place
            else None
        )

    class Meta:
        model = EventScheduleItem
        fields = ('title', 'starts_at', 'ends_at', 'position', 'place', 'structured_data_warnings')


class CreativeWorkSerializer(serializers.ModelSerializer):
    same_as = serializers.SerializerMethodField()

    def get_same_as(self, obj):
        return verified_urls(obj)

    class Meta:
        model = CreativeWork
        fields = ('id', 'title', 'description', 'source_url', 'same_as')


class EventSerializer(serializers.ModelSerializer):
    parent = serializers.SerializerMethodField()
    occurrences_url = serializers.SerializerMethodField()
    previous_start_dates = serializers.SerializerMethodField()
    work = serializers.SerializerMethodField()
    performers = serializers.SerializerMethodField()
    id = serializers.UUIDField(read_only=True)
    place = PlaceSerializer(read_only=True)
    organizer = serializers.SerializerMethodField()
    publisher = serializers.SerializerMethodField()
    categories = CategorySerializer(many=True, read_only=True)
    audiences = AudienceSerializer(many=True, read_only=True)
    schedule = EventScheduleItemSerializer(source='schedule_items', many=True, read_only=True)
    admission_options = serializers.SerializerMethodField()
    links = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    language_code = serializers.SerializerMethodField()
    time_zone = serializers.SerializerMethodField()
    license_url = serializers.SerializerMethodField()
    schema_url = serializers.SerializerMethodField()
    rdf_url = serializers.SerializerMethodField()
    calendar_url = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = (
            'id',
            'slug',
            'title',
            'event_kind',
            'parent',
            'occurrences_url',
            'previous_start_dates',
            'work',
            'performers',
            'accessibility',
            'summary',
            'description',
            'language_code',
            'time_zone',
            'starts_at',
            'ends_at',
            'event_status',
            'attendance_mode',
            'admission_type',
            'admission_options',
            'place',
            'location_details',
            'online_url',
            'organizer',
            'publisher',
            'contribution_role',
            'categories',
            'audiences',
            'schedule',
            'links',
            'image',
            'source_url',
            'description_license',
            'license_url',
            'schema_url',
            'rdf_url',
            'calendar_url',
            'updated_at',
        )

    def get_parent(self, obj):
        if not obj.parent_id:
            return None
        parent = obj.parent
        return {
            'id': str(parent.pk),
            'slug': parent.slug,
            'title': parent.title,
            'url': reverse(
                'public-event-page', kwargs={'slug': parent.slug}, request=self.context['request']
            ),
        }

    def get_occurrences_url(self, obj):
        return reverse(
            'event-occurrences', kwargs={'slug': obj.slug}, request=self.context['request']
        )

    def get_previous_start_dates(self, obj):
        return [item.previous_start.isoformat() for item in obj.date_changes.all()]

    def get_performers(self, obj):
        return [
            {
                'id': str(p.pk),
                'name': p.name,
                'schema_type': p.schema_type,
                'source_url': p.source_url,
                'same_as': verified_urls(p),
            }
            for p in public_performers(obj)
        ]

    def get_work(self, obj):
        return CreativeWorkSerializer(obj.work).data if obj.work_id and obj.work.is_public else None

    def get_publisher(self, obj):
        if obj.publisher_id and obj.publisher.is_verified:
            return OrganizationSerializer(obj.publisher, context=self.context).data
        return None

    def get_organizer(self, obj):
        if obj.organizer_id:
            if not obj.organizer.is_verified:
                return {'name': obj.organizer.official_name}
            return OrganizationSerializer(obj.organizer, context=self.context).data
        return {'name': obj.external_organizer_name}

    def get_language_code(self, obj):
        return obj.language_code or None

    def get_time_zone(self, obj):
        return obj.time_zone or None

    def get_image(self, obj):
        reusable_licenses = {Event.IMAGE_CC0, Event.IMAGE_CC_BY, Event.IMAGE_CC_BY_SA}
        if (
            not obj.include_image_in_open_data
            or not obj.image_url
            or obj.image_license not in reusable_licenses
        ):
            return None
        return {
            'url': obj.image_url,
            'license': obj.image_license,
            'credit': obj.image_credit,
            'source_url': obj.image_source_url,
        }

    def get_admission_options(self, obj):
        return public_admission_options(obj.admission_options)

    def get_links(self, obj):
        return public_links(obj.links)

    def get_license_url(self, obj):
        return license_url(obj.description_license)

    def get_schema_url(self, obj):
        return reverse('event-schema', kwargs={'slug': obj.slug}, request=self.context['request'])

    def get_rdf_url(self, obj):
        return reverse('event-rdf', kwargs={'slug': obj.slug}, request=self.context['request'])

    def get_calendar_url(self, obj):
        return reverse('event-calendar', kwargs={'slug': obj.slug}, request=self.context['request'])

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['online_url'] = data['online_url'] or None
        return data
