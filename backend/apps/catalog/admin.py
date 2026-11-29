from django.contrib import admin
from django.core.exceptions import ValidationError

from apps.catalog.models import ExternalIdentity, IdentityDecision
from apps.catalog.services.wikidata import ProviderUnavailable, review

from .models import Audience, Category, Place, PlaceAlias


@admin.register(Category, Audience)
class NamedCatalogAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'is_active', 'sort_order')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


class PlaceAliasInline(admin.TabularInline):
    model = PlaceAlias
    extra = 0


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ('name', 'kind', 'locality', 'region', 'is_active')
    list_filter = ('kind', 'is_active', 'country_code')
    search_fields = ('name', 'address', 'locality', 'region', 'aliases__name')
    readonly_fields = ('identity_key', 'normalized_name', 'created_at', 'updated_at')
    inlines = (PlaceAliasInline,)


@admin.register(ExternalIdentity)
class ExternalIdentityAdmin(admin.ModelAdmin):
    list_display = ('qid', 'state', 'source_url', 'checked_at', 'reviewed_at')
    list_filter = ('state',)
    search_fields = ('qid', 'source_url')
    readonly_fields = (
        'state',
        'checked_at',
        'reviewed_at',
        'reviewed_by',
        'created_at',
        'updated_at',
    )
    actions = ('verify', 'reject', 'unlink')

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not request.user.has_perm('catalog.verify_externalidentity'):
            return {}
        return actions

    def decide(self, request, queryset, state):
        for identity in queryset[:20]:
            try:
                review(identity, actor=request.user, state=state, notes=identity.review_notes)
                self.message_user(request, f'{identity.qid}: {identity.get_state_display()}')
            except (ValidationError, ProviderUnavailable) as error:
                self.message_user(request, str(error), level='ERROR')

    @admin.action(description='Confirmar correspondencia exacta y verificar QID')
    def verify(self, request, queryset):
        self.decide(request, queryset, 'verified')

    @admin.action(description='Rechazar correspondencia')
    def reject(self, request, queryset):
        self.decide(request, queryset, 'rejected')

    @admin.action(description='Desvincular referencia publicada')
    def unlink(self, request, queryset):
        self.decide(request, queryset, 'withdrawn')


@admin.register(IdentityDecision)
class IdentityDecisionAdmin(admin.ModelAdmin):
    list_display = ('identity', 'previous_state', 'new_state', 'created_at')
    readonly_fields = (
        'identity',
        'actor',
        'previous_state',
        'new_state',
        'qid',
        'source_url',
        'notes',
        'created_at',
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
