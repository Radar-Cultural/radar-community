from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect
from rest_framework.exceptions import APIException

from .models import EventProposal, ExchangeLog, SiteIntegration
from .services import review


class ProposalReviewForm(forms.ModelForm):
    decision = forms.ChoiceField(
        choices=(
            ('', 'Conservar pendiente'),
            ('accept', 'Aceptar y publicar o retirar'),
            ('reject', 'Rechazar'),
        ),
        required=False,
    )

    class Meta:
        model = EventProposal
        fields = ('review_note',)

    def clean(self):
        data = super().clean()
        if data.get('decision') and len(data.get('review_note', '').strip()) < 10:
            self.add_error('review_note', 'Documenta la decisión con al menos diez caracteres.')
        return data


@admin.register(EventProposal)
class EventProposalAdmin(admin.ModelAdmin):
    form = ProposalReviewForm
    list_display = ('id', 'binding', 'revision', 'action', 'state', 'created_at')
    list_filter = ('state', 'action')
    fields = (
        'binding',
        'revision',
        'base_radar_revision',
        'action',
        'payload',
        'payload_hash',
        'terms_version',
        'conduct_version',
        'confirms_accuracy',
        'confirms_rights',
        'state',
        'created_at',
        'reviewed_by',
        'reviewed_at',
        'review_note',
        'decision',
    )
    readonly_fields = tuple(name for name in fields if name not in {'review_note', 'decision'})

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm('integrations.review_eventproposal') and (
            obj is None or obj.state == 'pending_review'
        )

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm('integrations.review_eventproposal')

    def get_fields(self, request, obj=None):
        if obj and obj.state != 'pending_review':
            return tuple(name for name in self.fields if name != 'decision')
        return self.fields

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.state != 'pending_review':
            return self.get_fields(request, obj)
        return self.readonly_fields

    def save_model(self, request, obj, form, change):
        decision = form.cleaned_data.get('decision')
        if not decision:
            obj.save(update_fields=('review_note',))
            return
        try:
            review(
                obj.pk,
                actor=request.user,
                accept=decision == 'accept',
                note=form.cleaned_data['review_note'],
            )
        except (PermissionDenied, ValidationError, APIException) as error:
            obj._review_failed = True
            self.message_user(request, str(error), level=messages.ERROR)
        obj.refresh_from_db()

    def response_change(self, request, obj):
        if getattr(obj, '_review_failed', False):
            return HttpResponseRedirect(request.path)
        return super().response_change(request, obj)


@admin.register(SiteIntegration)
class SiteIntegrationAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'domain',
        'organization',
        'verified_at',
        'revoked_at',
        'last_exchange_at',
    )
    readonly_fields = (
        'organization',
        'created_by',
        'name',
        'domain',
        'verified_at',
        'revoked_at',
        'created_at',
        'last_exchange_at',
        'last_result',
    )
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ExchangeLog)
class ExchangeLogAdmin(admin.ModelAdmin):
    list_display = ('integration', 'operation', 'result', 'created_at')
    readonly_fields = (
        'integration',
        'actor',
        'credential',
        'operation',
        'origin_id',
        'result',
        'created_at',
    )
    fields = readonly_fields

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
