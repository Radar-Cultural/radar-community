from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect

from . import services
from .models import Proposal, ProposalTransition


class ProposalModerationForm(forms.ModelForm):
    decision_action = forms.ChoiceField(
        label='Decisión editorial',
        choices=[('', 'Sin decisión nueva')]
        + [
            (ProposalTransition.ACTION_PUBLISH, 'Publicar el texto revisado'),
            (ProposalTransition.ACTION_RETURN, 'Devolver a borrador'),
            (ProposalTransition.ACTION_WITHDRAW, 'Retirar de la lectura pública'),
        ],
        required=False,
    )
    decision_reason = forms.CharField(
        label='Razón privada de la decisión',
        max_length=2000,
        required=False,
        widget=forms.Textarea,
    )
    github_issue_link = forms.URLField(
        label='Issue relacionada de Radar Community en GitHub (opcional)',
        required=False,
        max_length=500,
        help_text='Sólo un vínculo explícito: no publica ni sincroniza issues automáticamente.',
    )

    class Meta:
        model = Proposal
        fields = ()

    def clean(self):
        data = super().clean()
        if data.get('decision_action') and len(data.get('decision_reason', '').strip()) < 10:
            self.add_error('decision_reason', 'Documenta el motivo con al menos diez caracteres.')
        return data


class TransitionInline(admin.TabularInline):
    model = ProposalTransition
    fields = ('action', 'previous_state', 'new_state', 'reason', 'created_at')
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return services.can_moderate(request.user)

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    form = ProposalModerationForm
    list_display = ('title', 'kind', 'state', 'submitted_at', 'published_at')
    list_filter = ('state', 'kind')
    search_fields = ('title',)
    ordering = ('-submitted_at', 'id')
    readonly_fields = tuple(field.name for field in Proposal._meta.fields)
    fields = readonly_fields + ('decision_action', 'decision_reason', 'github_issue_link')
    inlines = (TransitionInline,)

    def has_view_permission(self, request, obj=None):
        return services.can_moderate(request.user)

    def has_change_permission(self, request, obj=None):
        return services.can_moderate(request.user)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not services.can_moderate(request.user):
            raise PermissionDenied('Se requiere permiso editorial.')
        action = form.cleaned_data.get('decision_action')
        if not action:
            return
        updated = services.moderate_proposal(
            actor=request.user,
            pk=obj.pk,
            action=action,
            reason=form.cleaned_data['decision_reason'],
            issue_url=form.cleaned_data.get('github_issue_link') or None,
        )
        for field in Proposal._meta.fields:
            setattr(obj, field.attname, getattr(updated, field.attname))

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except (ValidationError, services.ProposalConflict, PermissionDenied) as error:
            if request.method != 'POST' or not services.can_moderate(request.user):
                raise
            self.message_user(request, str(error), level=messages.ERROR)
            return HttpResponseRedirect(request.path)
