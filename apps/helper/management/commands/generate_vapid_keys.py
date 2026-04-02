from base64 import urlsafe_b64encode

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from django.core.management.base import BaseCommand
from py_vapid import Vapid01


class Command(BaseCommand):
    help = 'Generate VAPID keys for django-webpush.'

    def handle(self, *args, **options):
        vapid = Vapid01()
        vapid.generate_keys()

        public_key_bytes = vapid.public_key.public_bytes(
            encoding=Encoding.X962,
            format=PublicFormat.UncompressedPoint,
        )
        private_key_bytes = vapid.private_key.private_numbers().private_value.to_bytes(32, 'big')
        public_key = urlsafe_b64encode(public_key_bytes).decode().rstrip('=')
        private_key = urlsafe_b64encode(private_key_bytes).decode().rstrip('=')

        self.stdout.write(self.style.SUCCESS('VAPID keys generated successfully.'))
        self.stdout.write('')
        self.stdout.write('Set these values in your .env:')
        self.stdout.write(f'WEBPUSH_VAPID_PUBLIC_KEY="{public_key}"')
        self.stdout.write(f'WEBPUSH_VAPID_PRIVATE_KEY="{private_key}"')
        self.stdout.write('WEBPUSH_VAPID_ADMIN_EMAIL="admin@example.com"')