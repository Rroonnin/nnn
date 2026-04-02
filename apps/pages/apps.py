from django.apps import AppConfig


class PagesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pages"

    def ready(self):
        import apps.pages.signals

        # Setup scheduled tasks untuk sync data dari GenieACS
        try:
            from .schedules import setup_schedules
            setup_schedules()
        except Exception:
            pass