from django.conf import settings

def sidebar_app_settings(request):
    return {
        "SIDEBAR_APP_CONFIG": getattr(settings, "SIDEBAR_APP_CONFIG", []),
        "WEBPUSH_ENABLED": getattr(settings, "WEBPUSH_ENABLED", False),
        "WEBPUSH_VAPID_PUBLIC_KEY": getattr(settings, "WEBPUSH_VAPID_PUBLIC_KEY", ""),
    }
