from django_q.models import Schedule

def setup_schedules():
    """
    Daftarkan semua scheduled task Django-Q2.
    Dipanggil dari apps.py ready().
    Pakai get_or_create supaya tidak duplikat setiap kali server restart.
    """
    Schedule.objects.get_or_create(
        func='apps.pages.tasks.task_sync_devices',
        defaults={
            'name': 'Sync TR-069 Devices',
            'schedule_type': Schedule.MINUTES,
            'minutes': 5,
            'repeats': -1,
        }
    )