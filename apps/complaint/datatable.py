# apps/complaint/datatable.py
from apps.helper.datatable import DataTable, DataTableRegistry
from .models import Complaint

def status_badge(val, obj=None):
    if val == "waiting":
        return '<span class="badge badge-danger">Menunggu Pengerjaan</span>'
    if val == "success":
        return '<span class="badge badge-success">Selesai</span>'
    return val

class ComplaintDataTable(DataTable):
    key = 'complaint'
    name = 'Pengaduan'
    model = Complaint
    aPath = "complaint"
    fields = [
        "id",
        "title",
        "get_reporter_name",
        "complainant",
        "get_assignment_technician_names",
        "status",
        "created_at"
    ]
    column_labels = {
        "id": "ID",
        "title": "Judul",
        "get_reporter_name": "Pelapor",
        "complainant": "Nama Kontak",
        "get_assignment_technician_names": "Teknisi",
        "status": "Status",
        "created_at": "Dibuat Pada"
    }
    actions = []
    formatters = {
        "status": status_badge,
        "created_at": lambda v, o: v.strftime("%Y-%m-%d %H:%M") if v else "",
    }

    extra_select_related = []
    extra_prefetch_related = []

    create_url = 'create_complaint'
    list_url   = 'complaint_list'
    detail_url = 'complaint_detail'
    update_url = 'complaint_update'
    remove_url = 'complaint_remove'

    # custom query
    custom_query = True
    def custom_queryset(self, request, queryset):
        if request.user.groups.filter(name='User Role').exists():
            queryset = queryset.filter(user=request.user)
            return queryset
        return queryset

    def __init__(self):
        super().__init__()

# register
DataTableRegistry.register("complaint", ComplaintDataTable)
