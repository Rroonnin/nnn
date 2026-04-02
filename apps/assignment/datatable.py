# apps/assignment/datatable.py
from apps.helper.datatable import DataTable, DataTableRegistry
from .models import Assignment

def status_badge(val, obj=None):
    if val == "waiting":
        return '<span class="badge badge-danger">Menunggu Pengerjaan</span>'
    if val == "success":
        return '<span class="badge badge-success">Selesai</span>'
    return val

def source_type_display(val, obj=None):
    if val == "complaint":
        return "Pengaduan"
    else: 
        return val
    
class AssignmentDataTable(DataTable):
    key = 'assignment'
    name = 'Penugasan'
    model = Assignment
    aPath = "assignment"
    fields = [
        "id",
        "source_type",
        "get_reporter_name",
        "get_technician_names",
        "status",
        "created_at"
    ]
    column_labels = {
        "id": "ID",
        "source_type": "Jenis",
        "get_reporter_name": "Pelapor",
        "get_technician_names": "Teknisi",
        "status": "Status",
        "created_at": "Dibuat Pada"
    }
    actions = []
    formatters = {
        "source_type": source_type_display,
        "status": status_badge,
        "created_at": lambda v, o: v.strftime("%Y-%m-%d %H:%M") if v else "",
    }

    extra_select_related = []
    extra_prefetch_related = []

    create_url = 'create_assignment'
    list_url   = 'assignment_list'
    detail_url = 'assignment_detail'
    update_url = 'assignment_update'
    remove_url = 'assignment_remove'

    # custom query
    custom_query = True
    def custom_queryset(self, request, queryset):
        if request.user.groups.filter(name='Technician Role').exists():
            queryset = queryset.filter(technicians=request.user).distinct()
            return queryset
        return queryset

    def __init__(self):
        super().__init__()

# register
DataTableRegistry.register("assignment", AssignmentDataTable)
