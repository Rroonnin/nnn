from django.contrib import admin
from .models import Complaint, UnverifiedComplaint

@admin.register(Complaint)
class ComplaintAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'reporter_name',
        'complainant',
        'complaint_type_label',
        'assignment_technicians',
        'status_label',
        'created_at',
    )
    list_filter = ('status', 'complaint_type', 'created_at')
    search_fields = ('title', 'description', 'complainant', 'user__username', 'user__first_name', 'user__last_name')

    @admin.display(description='Pelapor')
    def reporter_name(self, obj):
        return obj.get_reporter_name()

    @admin.display(description='Jenis')
    def complaint_type_label(self, obj):
        return obj.get_complaint_type_display()

    @admin.display(description='Teknisi')
    def assignment_technicians(self, obj):
        return obj.get_assignment_technician_names()

    @admin.display(description='Status')
    def status_label(self, obj):
        return obj.get_status_display()


@admin.register(UnverifiedComplaint)
class UnverifiedComplaintAdmin(admin.ModelAdmin):
    list_display = (
        'ticket_code',
        'title',
        'complainant_name',
        'complaint_type_label',
        'status_label',
        'verified_by',
        'created_at',
    )
    list_filter = ('status', 'complaint_type', 'created_at')
    search_fields = (
        'ticket_code',
        'title',
        'description',
        'complainant_name',
        'complainant_phone',
        'complainant_email',
    )
    readonly_fields = ('ticket_code', 'created_at', 'updated_at', 'verified_at')

    @admin.display(description='Jenis')
    def complaint_type_label(self, obj):
        return obj.get_complaint_type_display()

    @admin.display(description='Status')
    def status_label(self, obj):
        return obj.get_status_display()
