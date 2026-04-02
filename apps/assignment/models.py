from django.utils import timezone
from django.conf import settings
from django.db import models
from django.contrib.auth.models import User
from django.db import transaction
from apps.complaint.models import Complaint
from apps.helper.helper import get_serial_number

class Assignment(models.Model):
    serial_number = models.IntegerField(null=True, blank=True)
    SOURCE_TYPES = (
        ('complaint', 'Pengaduan'),
        ('manual', 'Penugasan Khusus'),
    )

    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES)
    complaint = models.OneToOneField(Complaint, on_delete=models.CASCADE, null=True, blank=True, related_name='assignment')
    task_detail = models.TextField(default='Pengaduan')

    technician = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='assigned_tasks'
    )
    technicians = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        blank=True,
        related_name='assignment_teams'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    finish_at = models.DateTimeField(null=True, blank=True)

    user_approved = models.BooleanField(default=False)
    technician_approved = models.BooleanField(default=False)
    attachment          = models.ImageField(upload_to='lampiran_penyelesaian_pengaduan', blank=True, null=True)

    STATUS_TYPES = (
        ('waiting', 'Sedang Dalam Proses'),
        ('success', 'Selesai'),
    )
    status = models.CharField(max_length=30, choices=STATUS_TYPES, default='waiting')

    def __str__(self):
        return f"Assignment #{self.id}"

    def save(self, *args, **kwargs):
        if not self.pk:
            with transaction.atomic():
                self.serial_number = get_serial_number(Assignment, "serial_number")
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

        # Keep M2M team consistent for flows that still set only primary technician.
        if self.technician_id and not self.technicians.filter(pk=self.technician_id).exists():
            self.technicians.add(self.technician_id)

    def get_string_user_approved_status(self):
        if self.user_approved:
            return 'Disetujui'
        return 'Belum Disetujui'
    
    def get_string_technician_approved_status(self):
        if self.technician_approved:
            return 'Disetujui'
        return 'Belum Disetujui'

    def get_technician_names(self):
        names = [u.get_full_name() or u.username for u in self.technicians.all()]
        if names:
            return ', '.join(names)
        if self.technician:
            return self.technician.get_full_name() or self.technician.username
        return '-'

    def get_reporter_name(self):
        if self.complaint and self.complaint.user:
            return self.complaint.user.get_full_name() or self.complaint.user.username
        return '-'

class AssignmentProgress(models.Model):
    assignment = models.ForeignKey(
        Assignment,
        on_delete=models.CASCADE,
        related_name='progress_logs',
        null=True, blank=True
    )

    title = models.CharField(max_length=150)
    note = models.TextField(blank=True)

    VISIBILITY_CHOICES = [
        ('restricted', 'Internal'),
        ('public', 'Public'),
    ]
    visibility = models.CharField(max_length=20, choices=VISIBILITY_CHOICES, default='public')

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True
    )
    created_at = models.DateTimeField(default=timezone.now, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.assignment} - {self.title}'
