# apps/broadcast/datatable.py
from apps.helper.datatable import DataTable, DataTableRegistry
from .models import Broadcast
from apps.helper.helper import is_expired

def status_badge(val, obj=None):
    if is_expired(obj):
        return '<span class="badge badge-danger">Tidak Aktif</span>'
    if val == "active":
        return '<span class="badge badge-success">Aktif</span>'
    if val == "inactive":
        return '<span class="badge badge-danger">Tidak Aktif</span>'
    return val

class BroadcastDataTable(DataTable):
    key = 'broadcast'
    name = 'Pemberitahuan'
    model = Broadcast
    aPath = "broadcast"
    fields = [
        "id",
        "title",
        "day_active",
        "status",
        "created_at"
    ]
    column_labels = {
        "id": "ID",
        "title": "Judul",
        "day_active": "Durasi Aktif (Hari)",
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

    create_url = 'create_broadcast'
    list_url   = 'broadcast_list'
    detail_url = 'broadcast_detail'
    update_url = 'broadcast_update'
    remove_url = 'broadcast_remove'

    # custom query
    custom_query = False
    def custom_queryset(self, request, queryset):
        pass

    def __init__(self):
        super().__init__()

# register
DataTableRegistry.register("broadcast", BroadcastDataTable)
