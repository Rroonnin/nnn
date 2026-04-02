from django.db.models.signals import pre_save, post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone
from .models import Assignment, AssignmentProgress

@receiver(pre_save, sender=Assignment)
def delete_old_file_on_change(sender, instance, **kwargs):
    if not instance.pk:
        return  # new object, skip

    try:
        old_image = sender.objects.get(pk=instance.pk).attachment
    except sender.DoesNotExist:
        return

    new_image = instance.attachment

    if old_image and old_image != new_image:
        old_image.delete(save=False)

@receiver(post_delete, sender=Assignment)
def delete_file_on_delete(sender, instance, **kwargs):
    if instance.attachment:
        instance.attachment.delete(save=False)

@receiver(post_save, sender=Assignment)
def create_initial_progress(sender, instance, created, **kwargs):
    if created:
        created_by = instance.complaint.user if instance.complaint else None
        AssignmentProgress.objects.create(
            assignment=instance,
            title='Pengaduan Dibuat',
            note='Pengaduan berhasil dibuat dan siap diproses.',
            visibility='public',
            created_by=created_by,
            created_at=timezone.now(),
        )
