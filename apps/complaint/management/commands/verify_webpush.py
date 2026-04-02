from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from webpush.models import PushInformation


class Command(BaseCommand):
    help = 'Show webpush configuration and subscriber coverage for internal complaint notification roles.'

    def handle(self, *args, **options):
        User = get_user_model()
        internal_group_names = ['Admin Role', 'Supervisor Role', 'Technician Role']

        self.stdout.write('=== Web Push Verification ===')
        self.stdout.write(f"WEBPUSH_ENABLED: {getattr(settings, 'WEBPUSH_ENABLED', False)}")
        self.stdout.write(f"WEBPUSH_USE_ASYNC_QUEUE: {getattr(settings, 'WEBPUSH_USE_ASYNC_QUEUE', True)}")
        self.stdout.write('')

        total_subscriptions = PushInformation.objects.count()
        subscribed_user_ids = set(PushInformation.objects.values_list('user_id', flat=True))

        self.stdout.write(f'Total subscriptions saved: {total_subscriptions}')
        self.stdout.write(f'Total users with subscriptions: {len(subscribed_user_ids)}')
        self.stdout.write('')

        for group_name in internal_group_names:
            users = User.objects.filter(groups__name=group_name, is_active=True).distinct()
            total_users = users.count()
            subscribed_count = users.filter(id__in=subscribed_user_ids).count()
            missing_count = total_users - subscribed_count
            self.stdout.write(
                f"{group_name}: total={total_users}, subscribed={subscribed_count}, missing={missing_count}"
            )
