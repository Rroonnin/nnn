from django.apps import AppConfig


class AdminlteOverrideConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.adminlte_override'
