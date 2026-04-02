from django.db import models
from django.utils import timezone
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.pages.models import InternetPoint, FiberConnection

# --- Signal: otomatis update status fiber saat status InternetPoint berubah ---
@receiver(post_save, sender=InternetPoint)
def update_connected_fibers(sender, instance, **kwargs):
    """
    Setiap kali status InternetPoint berubah,
    cek semua FiberConnection yang terhubung ke point ini dan update statusnya.
    """
    connected_fibers = FiberConnection.objects.filter(
        models.Q(point_from=instance) | models.Q(point_to=instance),
        auto_status=True
    ).select_related('point_from', 'point_to')

    for fiber in connected_fibers:
        fiber.update_status_from_points()

@receiver(post_save, sender=InternetPoint)
def auto_provision_device(sender, instance, created, **kwargs):
    """
    Saat InternetPoint baru dibuat dengan monitoring_method = 'tr069',
    otomatis kirim task provision ke GenieACS untuk fetch data lengkap device.
    Hanya jalan saat created=True (bukan update).
    """
    if not created:
        return
    if instance.monitoring_method != 'tr069':
        return
    if not instance.genieacs_device_id:
        return

    from .services import provision_device
    provision_device(instance.genieacs_device_id)