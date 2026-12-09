from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from .models import (
    OrganizationAudit,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationProfile,
    User,
)


@admin.register(User)
class RadarUserAdmin(UserAdmin):
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            'Radar Cultural',
            {'fields': ('email', 'account_type', 'public_name', 'is_organizer')},
        ),
    )
    fieldsets = UserAdmin.fieldsets + (
        (
            'Radar Cultural',
            {
                'fields': (
                    'account_type',
                    'public_name',
                    'bio',
                    'is_organizer',
                    'organizer_enabled_at',
                    'terms_version',
                    'terms_accepted_at',
                    'email_verified_at',
                    'email_verified_status',
                )
            },
        ),
    )
    readonly_fields = (
        'organizer_enabled_at',
        'terms_accepted_at',
        'email_verified_at',
        'email_verified_status',
    )
    list_display = ('username', 'email', 'account_type', 'is_organizer', 'is_staff')

    @admin.display(boolean=True, description='Correo verificado')
    def email_verified_status(self, obj):
        return obj.email_verified


@admin.register(OrganizationProfile)
class OrganizationProfileAdmin(admin.ModelAdmin):
    list_display = ('official_name', 'is_verified', 'website', 'updated_at')
    list_filter = ('is_verified',)
    search_fields = ('official_name', 'contact_email')
    readonly_fields = ('verified_by', 'verified_at', 'created_at', 'updated_at')

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if not request.user.has_perm('accounts.verify_organization'):
            return (*fields, 'is_verified')
        return fields

    def save_model(self, request, obj, form, change):
        previous = OrganizationProfile.objects.get(pk=obj.pk) if change else None
        was_verified = previous.is_verified if previous else False
        if obj.is_verified != was_verified:
            if not request.user.has_perm('accounts.verify_organization'):
                raise PermissionDenied('No tienes permiso para verificar organizaciones.')
            if obj.is_verified:
                obj.verified_by = request.user
                obj.verified_at = timezone.now()
            else:
                obj.verified_by = None
                obj.verified_at = None
        elif previous:
            obj.verified_by_id = previous.verified_by_id
            obj.verified_at = previous.verified_at
        if previous:
            obj.user_id = previous.user_id
        super().save_model(request, obj, form, change)


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = ('organization', 'user', 'role', 'is_active')
    list_filter = ('role', 'is_active')
    readonly_fields = ('created_at', 'revoked_at')

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        return (*fields, 'organization', 'user') if obj else fields

    def has_delete_permission(self, request, obj=None):
        return False

    @transaction.atomic
    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        if request.method == 'POST' and object_id:
            membership = self.get_object(request, object_id)
            if membership:
                OrganizationProfile.objects.select_for_update().get(pk=membership.organization_id)
        return super().changeform_view(request, object_id, form_url, extra_context)

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        OrganizationProfile.objects.select_for_update().get(pk=obj.organization_id)
        obj.full_clean()
        obj.revoked_at = None if obj.is_active else timezone.now()
        super().save_model(request, obj, form, change)
        OrganizationAudit.objects.create(
            organization=obj.organization,
            actor=request.user,
            action='admin_saved_member',
            subject_id=obj.pk,
            details={'role': obj.role, 'active': obj.is_active},
        )


@admin.register(OrganizationInvitation)
class OrganizationInvitationAdmin(admin.ModelAdmin):
    list_display = ('organization', 'email', 'role', 'expires_at', 'accepted_at', 'revoked_at')
    readonly_fields = (
        'organization',
        'email',
        'role',
        'invited_by',
        'expires_at',
        'accepted_at',
        'revoked_at',
        'created_at',
    )
    exclude = ('token_hash',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrganizationAudit)
class OrganizationAuditAdmin(admin.ModelAdmin):
    list_display = ('organization', 'action', 'created_at')
    readonly_fields = ('organization', 'actor', 'action', 'subject_id', 'details', 'created_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# Registers the private request review; keeps its custom fields separate from profile editing.
from . import organization_request_admin  # noqa: E402,F401
