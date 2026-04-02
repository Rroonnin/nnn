from django.db.models.signals import pre_save, post_delete
from django.dispatch import receiver

from .models import Broadcast

@receiver(pre_save, sender=Broadcast)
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

@receiver(post_delete, sender=Broadcast)
def delete_file_on_delete(sender, instance, **kwargs):
    if instance.attachment:
        instance.attachment.delete(save=False)

