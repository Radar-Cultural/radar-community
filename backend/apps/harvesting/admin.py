from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect

from .models import Record, Revision, Run, Source
from .services import review


class ReviewForm(forms.ModelForm):
    decision = forms.ChoiceField(
        choices=(
            ('', 'Sin decisión'),
            ('accept', 'Aceptar y publicar o retirar'),
            ('reject', 'Rechazar'),
        ),
        required=False,
    )
    reason = forms.CharField(max_length=2000, required=False, widget=forms.Textarea)

    class Meta:
        model = Revision
        fields = ()

    def clean(self):
        data = super().clean()
        if data.get('decision') and len(data.get('reason', '').strip()) < 10:
            self.add_error('reason', 'Documenta la revisión con al menos diez caracteres.')
        return data


class ReadOnlyEditorialAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return (
            request.user.is_active
            and request.user.is_staff
            and request.user.has_perm('harvesting.review_revision')
        )

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)


@admin.register(Source)
class SourceAdmin(ReadOnlyEditorialAdmin):
    list_display = ('slug', 'name', 'is_active', 'configuration_version', 'updated_at')


@admin.register(Run)
class RunAdmin(ReadOnlyEditorialAdmin):
    list_display = (
        'id',
        'source',
        'format',
        'total',
        'created',
        'unchanged',
        'quarantined',
        'created_at',
    )
    list_filter = ('format',)
    list_select_related = ('source',)


@admin.register(Record)
class RecordAdmin(ReadOnlyEditorialAdmin):
    list_display = ('external_id', 'source', 'canonical_id', 'latest_revision')
    list_select_related = ('source',)
    search_fields = ('external_id',)


@admin.register(Revision)
class RevisionAdmin(ReadOnlyEditorialAdmin):
    form = ReviewForm
    list_display = ('id', 'record', 'number', 'action', 'state', 'created_at')
    list_filter = ('state', 'action')
    list_select_related = ('record',)

    def get_fields(self, request, obj=None):
        fields = tuple(field.name for field in Revision._meta.fields)
        return (
            fields + ('decision', 'reason')
            if obj and obj.state in {'pending_review', 'quarantined'}
            else fields
        )

    def has_change_permission(self, request, obj=None):
        return self.has_view_permission(request, obj) and (
            obj is None or obj.state in {'pending_review', 'quarantined'}
        )

    def save_model(self, request, obj, form, change):
        if form.cleaned_data.get('decision'):
            updated = review(
                actor=request.user,
                revision_id=obj.pk,
                accept=form.cleaned_data['decision'] == 'accept',
                reason=form.cleaned_data['reason'],
            )
            for field in Revision._meta.fields:
                setattr(obj, field.attname, getattr(updated, field.attname))

    def changeform_view(self, request, object_id=None, form_url='', extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except (ValidationError, PermissionDenied) as error:
            if request.method != 'POST' or not self.has_view_permission(request):
                raise
            self.message_user(request, str(error), level=messages.ERROR)
            return HttpResponseRedirect(request.path)
