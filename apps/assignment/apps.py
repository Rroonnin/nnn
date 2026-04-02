from django.apps import AppConfig

class AssignmentConfig(AppConfig):
    name = "apps.assignment"

    def ready(self):
        # import datatable baru dijalankan ketika app siap
        from .datatable import AssignmentDataTable
        from apps.helper.datatable import DataTableRegistry
        
        DataTableRegistry.register("assignment", AssignmentDataTable)

        import apps.assignment.signals
