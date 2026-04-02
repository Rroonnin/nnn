from django.db import models
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.crypto import get_random_string

User = get_user_model()

class Complaint(models.Model):

    class Meta:
        permissions = [
            ('can_view_statistic', 'Dapat Melihat Statistik Pengaduan')
        ]
        
    # Informasi Dasar Pengaduan
    user                = models.ForeignKey(User, on_delete=models.CASCADE)
    title               = models.CharField(max_length=200)
    description         = models.TextField()
    location            = models.CharField(max_length=200)
    complainant         = models.CharField(max_length=100)
    attachment          = models.ImageField(upload_to='lampiran_pengaduan', blank=True, null=True)

    COMPLAINT_TYPES     = (
        ("internet_down", "Internet tidak tersambung"),
        ("wifi_not_visible", "Wi-Fi tidak muncul"),
        ("app_access_error", "Tidak bisa akses aplikasi internal/website"),
        ("lan_disconnected", "Jaringan lokal (LAN) tidak tersambung"),
        ("network_printer_error", "Printer jaringan tidak bisa digunakan"),
        ("frequent_disconnect", "Koneksi sering putus"),
        ("device_offline", "Perangkat jaringan (router/switch) tidak menyala"),
        ("other", "Lainnya"),
    )
    complaint_type      = models.CharField(max_length=30, choices=COMPLAINT_TYPES, default='other')

    STATUS_LIST         = (
        ('waiting', 'Menunggu Konfirmasi'),
        ('process', 'Dalam Proses'),
        ('success', 'Selesai')
    )
    status              = models.CharField(max_length=30, choices=STATUS_LIST, default='waiting')
    created_at          = models.DateTimeField(auto_now_add=True)
    updated_at          = models.DateTimeField(auto_now=True)

    # Informasi Dasar Perangkat
    hardware_type       = models.CharField(max_length=200, blank=True, null=True)

    HARDWARE_STATUSES = (
        ('on', 'Hidup'),
        ('off', 'Mati'),
        ('unknown', 'Tidak Diketahui')
    )
    hardware_status     = models.CharField(max_length=30, choices=HARDWARE_STATUSES, default='unknown')
    natural_conditions  = models.TextField()

    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"

    def get_reporter_name(self):
        return self.user.get_full_name() or self.user.username

    def get_assignment_technician_names(self):
        assignment = getattr(self, 'assignment', None)
        if not assignment:
            return '-'
        return assignment.get_technician_names()


class UnverifiedComplaint(models.Model):
    STATUS_SUBMITTED = 'submitted'
    STATUS_VERIFIED = 'verified'
    STATUS_REJECTED = 'rejected'
    STATUS_CONVERTED = 'converted'

    STATUS_LIST = (
        (STATUS_SUBMITTED, 'Menunggu Verifikasi'),
        (STATUS_VERIFIED, 'Terverifikasi'),
        (STATUS_REJECTED, 'Ditolak'),
        (STATUS_CONVERTED, 'Dikonversi'),
    )

    ticket_code = models.CharField(max_length=20, unique=True, editable=False, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_LIST, default=STATUS_SUBMITTED)

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=200)
    complainant_name = models.CharField(max_length=100)
    complainant_phone = models.CharField(max_length=30, blank=True)
    complainant_email = models.EmailField(blank=True)
    attachment = models.ImageField(upload_to='lampiran_pengaduan_unverified', blank=True, null=True)

    complaint_type = models.CharField(max_length=30, choices=Complaint.COMPLAINT_TYPES, default='other')
    hardware_type = models.CharField(max_length=200, blank=True, null=True)
    hardware_status = models.CharField(max_length=30, choices=Complaint.HARDWARE_STATUSES, default='unknown')
    natural_conditions = models.TextField(blank=True)

    submitted_ip = models.GenericIPAddressField(null=True, blank=True)
    submitted_user_agent = models.CharField(max_length=255, blank=True)

    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_unverified_complaints'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_note = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)

    converted_complaint = models.OneToOneField(
        Complaint,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='source_unverified',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.ticket_code} - {self.title}"

    def save(self, *args, **kwargs):
        if not self.ticket_code:
            self.ticket_code = self.generate_ticket_code()
        super().save(*args, **kwargs)

    @staticmethod
    def generate_ticket_code():
        return f"UVC-{get_random_string(8).upper()}"

    def verify(self, verified_by=None, note=''):
        if self.status != self.STATUS_SUBMITTED:
            raise ValidationError('Hanya pengaduan submitted yang dapat diverifikasi.')

        self.status = self.STATUS_VERIFIED
        self.verified_by = verified_by
        self.verified_at = timezone.now()
        self.verification_note = note
        self.rejection_reason = ''
        self.save(update_fields=[
            'status',
            'verified_by',
            'verified_at',
            'verification_note',
            'rejection_reason',
            'updated_at',
        ])

    def reject(self, rejected_by=None, reason='', note=''):
        if self.status != self.STATUS_SUBMITTED:
            raise ValidationError('Hanya pengaduan submitted yang dapat ditolak.')
        if not reason or not reason.strip():
            raise ValidationError('Alasan penolakan wajib diisi.')

        self.status = self.STATUS_REJECTED
        self.verified_by = rejected_by
        self.verified_at = timezone.now()
        self.rejection_reason = reason.strip()
        self.verification_note = note
        self.save(update_fields=[
            'status',
            'verified_by',
            'verified_at',
            'rejection_reason',
            'verification_note',
            'updated_at',
        ])

    def mark_converted(self, complaint):
        if self.status != self.STATUS_VERIFIED:
            raise ValidationError('Pengaduan harus berstatus verified sebelum dikonversi.')
        if self.converted_complaint_id:
            raise ValidationError('Pengaduan sudah pernah dikonversi.')

        self.status = self.STATUS_CONVERTED
        self.converted_complaint = complaint
        self.save(update_fields=['status', 'converted_complaint', 'updated_at'])
