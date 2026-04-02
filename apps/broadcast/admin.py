from django.contrib import admin
from .models import Broadcast

@admin.register(Broadcast)
class BroadcastAdmin(admin.ModelAdmin):
    list_display = ('title', 'description', 'day_active', 'get_status_display', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('title', 'description')
