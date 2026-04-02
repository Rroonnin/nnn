import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django_q.tasks import async_task
from webpush import send_user_notification

from .models import Complaint, UnverifiedComplaint


logger = logging.getLogger(__name__)
User = get_user_model()


def _send_to_internal_recipients(payload, event_label='complaint-event'):
    if not getattr(settings, 'WEBPUSH_ENABLED', False):
        return

    recipients = User.objects.filter(
        groups__name__in=['Admin Role', 'Supervisor Role', 'Technician Role'],
        is_active=True,
    ).distinct()

    for user in recipients:
        try:
            send_user_notification(user=user, payload=payload, ttl=1000)
        except Exception as exc:
            logger.warning(
                'Failed sending push (%s, user=%s): %s',
                event_label,
                user.id,
                exc,
            )


def queue_unverified_complaint_created_notification(unverified_id):
    if not getattr(settings, 'WEBPUSH_ENABLED', False):
        return

    if not getattr(settings, 'WEBPUSH_USE_ASYNC_QUEUE', True):
        send_unverified_complaint_created_notification_by_id(unverified_id)
        return

    try:
        async_task(
            'apps.complaint.notification_tasks.send_unverified_complaint_created_notification_by_id',
            unverified_id,
            task_name=f'unverified-push-{unverified_id}',
            q_options={'timeout': 45},
        )
    except Exception as exc:
        logger.warning('Queue push failed for unverified complaint %s: %s', unverified_id, exc)
        send_unverified_complaint_created_notification_by_id(unverified_id)


def queue_complaint_created_notification(complaint_id):
    if not getattr(settings, 'WEBPUSH_ENABLED', False):
        return

    if not getattr(settings, 'WEBPUSH_USE_ASYNC_QUEUE', True):
        send_complaint_created_notification_by_id(complaint_id)
        return

    try:
        async_task(
            'apps.complaint.notification_tasks.send_complaint_created_notification_by_id',
            complaint_id,
            task_name=f'complaint-push-{complaint_id}',
            q_options={'timeout': 45},
        )
    except Exception as exc:
        logger.warning('Queue push failed for complaint %s: %s', complaint_id, exc)
        send_complaint_created_notification_by_id(complaint_id)


def send_unverified_complaint_created_notification(unverified):
    """Send web push to internal teams when public complaint is submitted."""
    payload = {
        'head': 'Pengaduan Publik Baru',
        'body': f"{unverified.ticket_code} - {unverified.title[:60]}",
        'icon': '/static/img/logo-dumai-head.png',
        'url': f"/complaint/unverified/{unverified.id}/detail",
    }
    _send_to_internal_recipients(payload, event_label=f'unverified:{unverified.ticket_code}')


def send_unverified_complaint_created_notification_by_id(unverified_id):
    try:
        unverified = UnverifiedComplaint.objects.get(id=unverified_id)
    except UnverifiedComplaint.DoesNotExist:
        return
    send_unverified_complaint_created_notification(unverified)


def send_complaint_created_notification(complaint):
    """Send web push to internal teams when official complaint is created."""
    reporter = complaint.get_reporter_name()
    payload = {
        'head': 'Pengaduan Resmi Baru',
        'body': f"#{complaint.id} - {complaint.title[:60]} ({reporter})",
        'icon': '/static/img/logo-dumai-head.png',
        'url': f"/complaint/{complaint.id}/detail",
    }
    _send_to_internal_recipients(payload, event_label=f'complaint:{complaint.id}')


def send_complaint_created_notification_by_id(complaint_id):
    try:
        complaint = Complaint.objects.get(id=complaint_id)
    except Complaint.DoesNotExist:
        return
    send_complaint_created_notification(complaint)
