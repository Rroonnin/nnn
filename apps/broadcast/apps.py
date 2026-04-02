# apps/broadcast/apps.py

from django.apps import AppConfig

class BroadcastConfig(AppConfig):
    name = "apps.broadcast"

    def ready(self):
        # import datatable baru dijalankan ketika app siap
        from .datatable import BroadcastDataTable
        from apps.helper.datatable import DataTableRegistry
        
        DataTableRegistry.register("broadcast", BroadcastDataTable)

        import apps.broadcast.signals