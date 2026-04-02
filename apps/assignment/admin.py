from django.contrib import admin
from django.contrib.auth import get_user_model
from django import forms
from .models import Assignment, AssignmentProgress


User = get_user_model()


class AssignmentAdminForm(forms.ModelForm):
    class Meta:
        model = Assignment
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        technician_qs = User.objects.filter(groups__name='Technician Role').distinct()

        self.fields['technician'].queryset = technician_qs
        self.fields['technician'].label = 'Penanggung Jawab'
        self.fields['technician'].required = True

        self.fields['technicians'].queryset = technician_qs
        self.fields['technicians'].label = 'Daftar Teknisi'
        self.fields['technicians'].required = True
        self.fields['technicians'].help_text = 'Minimal 1 teknisi. Penanggung jawab akan otomatis masuk daftar teknisi.'

        complaint_field = self.fields.get('complaint')
        if complaint_field:
            complaint_field.queryset = complaint_field.queryset.select_related('user')
            complaint_field.label_from_instance = (
                lambda complaint: f"{complaint.user.get_full_name() or complaint.user.username} - {complaint.title}"
            )

        serial_field = self.fields.get('serial_number')
        if serial_field:
            serial_field.label = 'Serial Number'
            serial_field.required = False

    def clean(self):
        cleaned_data = super().clean()
        technician = cleaned_data.get('technician')
        technicians = cleaned_data.get('technicians')

        if not technicians:
            self.add_error('technicians', 'Daftar teknisi wajib diisi minimal 1 orang.')
            return cleaned_data

        if technician and technician not in technicians:
            technicians = technicians | User.objects.filter(pk=technician.pk)
            cleaned_data['technicians'] = technicians

        return cleaned_data

@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    form = AssignmentAdminForm
    list_display = (
        'id',
        'source_type',
        'reporter_name',
        'complaint',
        'get_technician_names',
        'created_at',
        'finish_at',
        'user_approved',
        'technician_approved',
    )

    list_filter = (
        'source_type',
        'user_approved',
        'technician_approved',
        'created_at',
        'finish_at',
    )

    search_fields = (
        'complaint__title',       # Sesuaikan field complaint
        'task_detail',
        'technicians__username',
        'technicians__first_name',
        'technicians__last_name',
    )

    readonly_fields = ('created_at',)

    def get_fields(self, request, obj=None):
        fields = list(super().get_fields(request, obj))
        # On add form, serial number is generated automatically by model.save().
        if obj is None and 'serial_number' in fields:
            fields.remove('serial_number')
        return fields

    def _technician_queryset(self):
        return User.objects.filter(groups__name='Technician Role').distinct()

    @admin.display(description='Pelapor')
    def reporter_name(self, obj):
        return obj.get_reporter_name()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'technician':
            kwargs['queryset'] = self._technician_queryset()
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == 'technicians':
            kwargs['queryset'] = self._technician_queryset()
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    class Media:
        css = {
            'all': ('admin/css/assignment_admin.css',)
        }
        js = ('admin/js/assignment_admin.js',)

@admin.register(AssignmentProgress)
class AssignmentProgressAdmin(admin.ModelAdmin):
    fields = (
        'assignment',
        'title',
        'note',
        'visibility',
        'created_at',
    )

    readonly_fields = ()
