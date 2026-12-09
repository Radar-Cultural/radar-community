"""Human review is deliberately separate from ordinary profile and membership editing."""

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect

from .models import OrganizationRequest, OrganizationRequestDecision
from .services import organization_requests as intake


class ReviewForm(forms.ModelForm):
    decision_action = forms.ChoiceField(
        label='Decisión',
        required=False,
        choices=[
            ('', 'Sin decisión nueva'),
            ('approved', 'Aprobar acceso inicial'),
            ('rejected', 'Rechazar'),
        ],
    )
    response_to_requester = forms.CharField(
        label='Respuesta visible para la persona solicitante',
        required=False,
        max_length=1000,
        widget=forms.Textarea,
        help_text='No incluyas notas privadas, documentos ni datos de terceros.',
    )
    verification_method = forms.ChoiceField(
        label='Método de comprobación humana',
        required=False,
        choices=[
            ('', 'Selecciona un método'),
            *OrganizationRequestDecision._meta.get_field('method').choices,
        ],
    )
    private_note = forms.CharField(
        label='Comprobación privada de control y representación',
        required=False,
        max_length=2000,
        widget=forms.Textarea,
    )
    reviewed_sources = forms.CharField(
        label='Fuentes públicas revisadas (una URL por línea, máximo cinco)',
        required=False,
        max_length=2504,
        widget=forms.Textarea,
    )
    confirms_identity = forms.BooleanField(
        label='Comprobé el control de la cuenta solicitante', required=False
    )
    confirms_authority = forms.BooleanField(
        label='Comprobé su autorización para representar a esta organización', required=False
    )

    class Meta:
        model = OrganizationRequest
        fields = ()


class DecisionInline(admin.StackedInline):
    model = OrganizationRequestDecision
    fields = (
        'reviewer',
        'decision',
        'feedback',
        'method',
        'internal_note',
        'sources',
        'created_at',
    )
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return intake.can_review(request.user)


@admin.register(OrganizationRequest)
class OrganizationRequestAdmin(admin.ModelAdmin):
    form = ReviewForm
    list_display = ('id', 'kind', 'state', 'name', 'submitted_at', 'closed_at')
    list_filter = ('state', 'kind')
    ordering = ('-submitted_at', '-created_at', 'id')
    search_fields = ('name',)
    readonly_fields = tuple(
        field.name
        for field in OrganizationRequest._meta.fields
        if field.name not in {'fingerprint', 'email_stamp', 'credential_stamp'}
    )
    fields = readonly_fields + (
        'decision_action',
        'response_to_requester',
        'verification_method',
        'private_note',
        'reviewed_sources',
        'confirms_identity',
        'confirms_authority',
    )
    inlines = (DecisionInline,)

    def has_view_permission(self, request, obj=None):
        return intake.can_review(request.user)

    def has_change_permission(self, request, obj=None):
        return intake.can_review(request.user)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        if not intake.can_review(request.user):
            raise PermissionDenied
        fields = form.cleaned_data
        if not fields.get('decision_action'):
            return
        updated = intake.decide(
            obj.pk,
            actor=request.user,
            decision=fields['decision_action'],
            feedback=fields.get('response_to_requester', ''),
            method=fields.get('verification_method', ''),
            internal_note=fields.get('private_note', ''),
            sources=[
                line.strip()
                for line in fields.get('reviewed_sources', '').splitlines()
                if line.strip()
            ],
            confirms_identity=fields.get('confirms_identity', False),
            confirms_authority=fields.get('confirms_authority', False),
        )
        for field in OrganizationRequest._meta.fields:
            setattr(obj, field.attname, getattr(updated, field.attname))

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except (ValidationError, intake.RequestConflict, PermissionDenied) as error:
            if request.method != 'POST' or not intake.can_review(request.user):
                raise
            self.message_user(request, str(error), level=messages.ERROR)
            return HttpResponseRedirect(request.path)
