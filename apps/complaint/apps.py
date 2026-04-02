# apps/complaint/apps.py

from django.apps import AppConfig

class ComplaintConfig(AppConfig):
    name = "apps.complaint"

    def ready(self):
        # import datatable baru dijalankan ketika app siap
        from .datatable import ComplaintDataTable
        from apps.helper.datatable import DataTableRegistry
        
        DataTableRegistry.register("complaint", ComplaintDataTable)

        import apps.complaint.signals
