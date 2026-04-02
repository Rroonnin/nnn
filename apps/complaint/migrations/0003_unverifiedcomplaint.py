# Generated manually for unverified complaint flow

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('complaint', '0002_alter_complaint_options'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='UnverifiedComplaint',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('ticket_code', models.CharField(db_index=True, editable=False, max_length=20, unique=True)),
                ('status', models.CharField(choices=[('submitted', 'Menunggu Verifikasi'), ('verified', 'Terverifikasi'), ('rejected', 'Ditolak'), ('converted', 'Dikonversi')], default='submitted', max_length=20)),
                ('title', models.CharField(max_length=200)),
                ('description', models.TextField()),
                ('location', models.CharField(max_length=200)),
                ('complainant_name', models.CharField(max_length=100)),
                ('complainant_phone', models.CharField(blank=True, max_length=30)),
                ('complainant_email', models.EmailField(blank=True, max_length=254)),
                ('attachment', models.ImageField(blank=True, null=True, upload_to='lampiran_pengaduan_unverified')),
                ('complaint_type', models.CharField(choices=[('internet_down', 'Internet tidak tersambung'), ('wifi_not_visible', 'Wi-Fi tidak muncul'), ('app_access_error', 'Tidak bisa akses aplikasi internal/website'), ('lan_disconnected', 'Jaringan lokal (LAN) tidak tersambung'), ('network_printer_error', 'Printer jaringan tidak bisa digunakan'), ('frequent_disconnect', 'Koneksi sering putus'), ('device_offline', 'Perangkat jaringan (router/switch) tidak menyala'), ('other', 'Lainnya')], default='other', max_length=30)),
                ('hardware_type', models.CharField(blank=True, max_length=200, null=True)),
                ('hardware_status', models.CharField(choices=[('on', 'Hidup'), ('off', 'Mati'), ('unknown', 'Tidak Diketahui')], default='unknown', max_length=30)),
                ('natural_conditions', models.TextField(blank=True)),
                ('submitted_ip', models.GenericIPAddressField(blank=True, null=True)),
                ('submitted_user_agent', models.CharField(blank=True, max_length=255)),
                ('verified_at', models.DateTimeField(blank=True, null=True)),
                ('verification_note', models.TextField(blank=True)),
                ('rejection_reason', models.TextField(blank=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('converted_complaint', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='source_unverified', to='complaint.complaint')),
                ('verified_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='verified_unverified_complaints', to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
