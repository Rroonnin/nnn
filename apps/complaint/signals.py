from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Complaint, UnverifiedComplaint
from .notification_tasks import (
    queue_complaint_created_notification,
    queue_unverified_complaint_created_notification,
)

@receiver(pre_save, sender=Complaint)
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

@receiver(post_delete, sender=Complaint)
def delete_file_on_delete(sender, instance, **kwargs):
    if instance.attachment:
        instance.attachment.delete(save=False)


@receiver(post_save, sender=UnverifiedComplaint)
def notify_on_unverified_complaint_created(sender, instance, created, **kwargs):
    if not created:
        return
    queue_unverified_complaint_created_notification(instance.id)


@receiver(post_save, sender=Complaint)
def notify_on_complaint_created(sender, instance, created, **kwargs):
    if not created:
        return
    queue_complaint_created_notification(instance.id)

