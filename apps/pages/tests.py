from django.test import TestCase
from django.test import override_settings
from django.utils import timezone

from .models import InternetPoint
from . import services


class GenieACSTests(TestCase):
    def setUp(self):
        # reset any existing InternetPoint records
        InternetPoint.objects.all().delete()

    def test_import_tr069_devices_creates(self):
        # simulate two devices returned by GenieACS
        services.get_all_devices = lambda: [
            {'device_id': 'DEV1', 'status': 'online'},
            {'device_id': 'DEV2', 'status': 'offline'},
        ]
        created, skipped = services.import_tr069_devices(create_missing=True)
        self.assertEqual(created, 2)
        self.assertEqual(skipped, 0)
        self.assertEqual(InternetPoint.objects.count(), 2)
        self.assertEqual(InternetPoint.objects.get(genieacs_device_id='DEV1').status, 'online')
        self.assertEqual(InternetPoint.objects.get(genieacs_device_id='DEV2').status, 'offline')

        # calling again should not create duplicates
        created2, skipped2 = services.import_tr069_devices(create_missing=True)
        self.assertEqual(created2, 0)
        self.assertEqual(skipped2, 2)

    def test_sync_all_with_creation(self):
        # prepare dummy device data with minimal fields required by sync
        services.get_all_devices = lambda: [{
            'device_id': 'DEV1',
            'status': 'online',
            'last_inform': None,
            'uptime': None,
            'software_version': '',
            'wan_ip': '',
            'rx_power': None,
        }]
        result = services.sync_all_tr069_points(create_missing=True)
        self.assertEqual(result['success'], 1)
        self.assertEqual(InternetPoint.objects.filter(genieacs_device_id='DEV1').count(), 1)
        point = InternetPoint.objects.get(genieacs_device_id='DEV1')
        self.assertEqual(point.status, 'online')

    @override_settings(USE_TZ=False, TIME_ZONE='Asia/Jakarta')
    def test_determine_status_works_when_use_tz_false(self):
        now = timezone.now()
        last_inform_str = now.isoformat() + 'Z'

        status, parsed_time = services._determine_status(last_inform_str)

        self.assertEqual(status, 'online')
        self.assertIsNotNone(parsed_time)
