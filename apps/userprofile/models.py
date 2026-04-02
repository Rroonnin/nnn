from django.db import models
from django.contrib.auth.models import User

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    TITLE_CHOICES = (
        ('tenaga-analis-jaringan', 'TENAGA ANALIS JARINGAN'),
        ('operator-layanan-operasional', 'OPERATOR LAYANAN OPERASIONAL'),
        ('pengelola-sistem-jaringan-informasi', 'PENGELOLA SISTEM DAN JARINGAN INFORMASI'),
        ('pranata-komputer', 'Pranata Komputer')
    )
    title = models.CharField(max_length=50, choices=TITLE_CHOICES, blank=True, null=True)
    nip = models.CharField(max_length=50, blank=True, null=True)
    grade = models.CharField(max_length=100, blank=True, null=True)

    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    phonenumber = models.CharField(max_length=20, blank=True)
    address = models.CharField(max_length=255, blank=True)

    # Grafana Dashboard
    dashboard_uid = models.CharField(max_length=30, blank=True)
    view_panel_number = models.SmallIntegerField(default=0)

    def __str__(self):
        return f"{self.user.username} Profile"
