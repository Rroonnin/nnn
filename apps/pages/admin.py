from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django import forms
import json
from .models import InternetPoint, FiberConnection, DeviceParameterProfile

class InternetPointAdminForm(forms.ModelForm):
    class Meta:
        model = InternetPoint
        fields = "__all__"

    class Media:
        css = {
            'all': (
                'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css',
            )
        }
        js = (
            'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js',
            'assets/js/admin-map.js',
        )

@admin.register(InternetPoint)
class InternetPointAdmin(admin.ModelAdmin):
    form = InternetPointAdminForm
    list_display = ("name", "status_badge", "provider", "latitude", "longitude", 'description', 'point_type')
    list_filter = ('status', 'point_type', 'provider')
    search_fields = ("name", "provider")
    actions = ['action_import_tr069', 'action_provision_device', 'action_sync_device', 'action_refresh_raw_profile']

    def status_badge(self, obj):
        colors = {
            'online': '#198754',
            'offline': '#dc3545',
            'unknown': '#6c757d',
        }
        labels = {
            'online': 'Online',
            'offline': 'Offline',
            'unknown': 'Unknown',
        }
        color = colors.get(obj.status, '#6c757d')
        label = labels.get(obj.status, obj.get_status_display())
        return mark_safe(
            f'<span style="display:inline-flex;align-items:center;gap:5px;padding:1px 7px;'
            f'border-radius:999px;font-size:11px;line-height:1.1;font-weight:600;'
            f'white-space:nowrap;color:#fff;background:{color};">'
            f'<span style="width:6px;height:6px;border-radius:50%;background:#fff;display:inline-block;"></span>'
            f'{label}</span>'
        )

    status_badge.short_description = 'Status'
    status_badge.admin_order_field = 'status'

    def action_import_tr069(self, request, queryset):
        """Ambil daftar semua device TR‑069 dari GenieACS dan tambahkan yang
        belum ada ke tabel InternetPoint.  Parameter ``queryset`` diabaikan
        karena operasi berlaku global.
        """
        from .services import import_tr069_devices
        created, skipped = import_tr069_devices(create_missing=True)
        self.message_user(
            request,
            f"Import selesai: {created} point dibuat, {skipped} dilewati.",
            messages.SUCCESS
        )

    def action_provision_device(self, request, queryset):
        """Fetch data lengkap dari GenieACS untuk device yang dipilih."""
        from .services import provision_device
        success = failed = skipped = 0
        failed_ids = []
        for point in queryset:
            if point.monitoring_method != 'tr069' or not point.genieacs_device_id:
                skipped += 1
                continue
            result = provision_device(point.genieacs_device_id)
            if result:
                success += 1
            else:
                failed += 1
                failed_ids.append(point.genieacs_device_id)
        self.message_user(
            request,
            f"Provision selesai: {success} berhasil, {failed} gagal, {skipped} dilewati.",
            messages.SUCCESS if failed == 0 else messages.WARNING
        )
        if failed_ids:
            preview = ", ".join(failed_ids[:5])
            suffix = " ..." if len(failed_ids) > 5 else ""
            self.message_user(
                request,
                f"Device gagal: {preview}{suffix}",
                messages.WARNING,
            )
    action_import_tr069.short_description = "Import device baru dari GenieACS"

    action_provision_device.short_description = "Provision device (fetch data dari GenieACS)"

    def action_sync_device(self, request, queryset):
        """Sync status device yang dipilih dari GenieACS sekarang."""
        from .services import sync_device_status
        success = failed = skipped = 0
        for point in queryset:
            if point.monitoring_method != 'tr069' or not point.genieacs_device_id:
                skipped += 1
                continue
            result = sync_device_status(point)
            if result:
                success += 1
            else:
                failed += 1
        self.message_user(
            request,
            f"Sync selesai: {success} berhasil, {failed} gagal, {skipped} dilewati.",
            messages.SUCCESS if failed == 0 else messages.WARNING
        )
    action_sync_device.short_description = "Sync status sekarang (dari GenieACS)"

    def action_refresh_raw_profile(self, request, queryset):
        """Force refresh raw parameter profile dari GenieACS untuk device terpilih."""
        from .services import refresh_device_profile_raw

        success = failed = skipped = 0
        failed_msgs = []

        for point in queryset:
            if point.monitoring_method != 'tr069' or not point.genieacs_device_id:
                skipped += 1
                continue

            ok, msg = refresh_device_profile_raw(point.genieacs_device_id)
            if ok:
                success += 1
            else:
                failed += 1
                failed_msgs.append(msg)

        self.message_user(
            request,
            f"Refresh raw profile selesai: {success} berhasil, {failed} gagal, {skipped} dilewati.",
            messages.SUCCESS if failed == 0 else messages.WARNING,
        )

        if failed_msgs:
            preview = '; '.join(failed_msgs[:3])
            suffix = ' ...' if len(failed_msgs) > 3 else ''
            self.message_user(request, f"Detail gagal: {preview}{suffix}", messages.WARNING)

    action_refresh_raw_profile.short_description = "Refresh raw parameter profile (GenieACS)"

class FiberConnectionAdminForm(forms.ModelForm):
    class Meta:
        model = FiberConnection
        fields = "__all__"
        widgets = {
            'route': forms.HiddenInput(),
        }

    class Media:
        css = {
            'all': (
                'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css',
            )
        }
        js = (
            'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js',
            'assets/js/admin-fiber.js',  # JS baru khusus fiber
        )


@admin.register(FiberConnection)
class FiberConnectionAdmin(admin.ModelAdmin):
    form = FiberConnectionAdminForm
    list_display = ('name', 'point_from', 'point_to', 'status', 'vendor', 'created_at')
    list_filter = ('status',)
    search_fields = ('name', 'vendor')

    # inject peta di bawah form
    readonly_fields = ('fiber_map_widget',)

    fieldsets = (
        ('Informasi Koneksi', {
            'fields': ('name', 'point_from', 'point_to', 'status', 'vendor', 'description')
        }),
        ('Jalur Kabel', {
            'fields': ('fiber_map_widget', 'route'),
            'classes': ('wide',),
            'description': 'Gambar jalur kabel dengan klik pada peta. Titik awal & akhir otomatis dari pilihan di atas.'
        }),
    )

    def fiber_map_widget(self, obj):
        return mark_safe('<div id="fiber-map" style="height:500px; width:100%; border-radius:8px; border:1px solid #ccc;"></div>')
    
    fiber_map_widget.short_description = 'Peta Jalur Fiber'


@admin.register(DeviceParameterProfile)
class DeviceParameterProfileAdmin(admin.ModelAdmin):
    list_display = ('oui', 'product_class', 'vendor_name', 'has_wifi_profile', 'is_complete', 'created_at')
    list_filter = ('vendor_name',)
    search_fields = ('oui', 'product_class', 'vendor_name')
    readonly_fields = ('created_at', 'updated_at', 'raw_parameters_table')
    
    fieldsets = (
        ('Identifikasi Device', {
            'fields': ('oui', 'product_class', 'vendor_name', 'notes')
        }),
        ('Path Parameter WiFi', {
            'fields': ('ssid_path', 'password_path'),
            'description': 'Path TR-069 untuk update SSID dan password WiFi'
        }),
        ('Path Parameter Lainnya', {
            'fields': ('rx_power_path', 'wan_ip_path'),
            'description': 'Path TR-069 untuk monitoring sinyal optik dan WAN IP'
        }),
        ('Raw Parameters', {
            'fields': ('raw_parameters_table', 'raw_parameters'),
            'classes': ('collapse',),
            'description': 'Data mentah dari GenieACS saat device pertama kali dideteksi. Gunakan untuk identifikasi path parameter.'
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def has_wifi_profile(self, obj):
        return bool(obj.has_wifi_profile)
    has_wifi_profile.short_description = 'WiFi Config'
    has_wifi_profile.boolean = True
    
    def is_complete(self, obj):
        return bool(obj.is_complete)
    is_complete.short_description = 'Complete'
    is_complete.boolean = True

    def _flatten_json_rows(self, data, parent_key=''):
        """Flatten nested JSON menjadi list row: (path, value, type)."""
        rows = []

        if isinstance(data, dict):
            for key, value in data.items():
                next_key = f"{parent_key}.{key}" if parent_key else str(key)
                rows.extend(self._flatten_json_rows(value, next_key))
        elif isinstance(data, list):
            for idx, value in enumerate(data):
                next_key = f"{parent_key}[{idx}]"
                rows.extend(self._flatten_json_rows(value, next_key))
        else:
            # Render primitive value sebagai string agar aman ditampilkan.
            if data is None:
                value_text = 'null'
            elif isinstance(data, bool):
                value_text = 'true' if data else 'false'
            elif isinstance(data, (dict, list)):
                value_text = json.dumps(data, ensure_ascii=False)
            else:
                value_text = str(data)
            rows.append((parent_key or '-', value_text, type(data).__name__))

        return rows

    def raw_parameters_table(self, obj):
        """Visualisasi raw_parameters JSON ke tabel statis (read-only)."""
        if not obj or not obj.raw_parameters:
            return '-'

        rows = self._flatten_json_rows(obj.raw_parameters)
        if not rows:
            return '-'

        body_rows = []
        for path, value, value_type in rows:
            body_rows.append(
                format_html(
                    '<tr><td style="white-space:nowrap;">{}</td><td style="word-break:break-word;">{}</td><td>{}</td></tr>',
                    path,
                    value,
                    value_type,
                )
            )

        uid = obj.pk or 'new'
        input_id = f'raw-params-search-{uid}'
        table_id = f'raw-params-table-{uid}'
        count_id = f'raw-params-count-{uid}'
        total_rows = len(rows)

        html = format_html(
            '<div style="margin-bottom:8px;">'
            '  <input id="{}" type="text" placeholder="Cari path/value/type..." '
            '         style="width:100%;max-width:420px;padding:6px 10px;border:1px solid #ced4da;border-radius:4px;">'
            '  <small id="{}" style="display:block;margin-top:6px;color:#6c757d;">Menampilkan {} dari {} baris</small>'
            '</div>'
            '<div style="max-height:420px;overflow:auto;border:1px solid #dee2e6;border-radius:4px;">'
            '  <table id="{}" style="width:100%;border-collapse:collapse;font-size:12px;">'
            '    <thead style="position:sticky;top:0;background:#f8f9fa;">'
            '      <tr>'
            '        <th style="text-align:left;padding:8px;border-bottom:1px solid #dee2e6;">Path</th>'
            '        <th style="text-align:left;padding:8px;border-bottom:1px solid #dee2e6;">Value</th>'
            '        <th style="text-align:left;padding:8px;border-bottom:1px solid #dee2e6;">Type</th>'
            '      </tr>'
            '    </thead>'
            '    <tbody>{}</tbody>'
            '  </table>'
            '</div>'
            '<script>'
            '(function(){{'
            '  var input = document.getElementById("{}");'
            '  var table = document.getElementById("{}");'
            '  var counter = document.getElementById("{}");'
            '  if (!input || !table || !counter) return;'
            '  var rows = table.querySelectorAll("tbody tr");'
            '  var total = rows.length;'
            '  input.addEventListener("input", function(){{'
            '    var q = (input.value || "").toLowerCase().trim();'
            '    var shown = 0;'
            '    rows.forEach(function(row){{'
            '      var txt = (row.textContent || "").toLowerCase();'
            '      var match = !q || txt.indexOf(q) !== -1;'
            '      row.style.display = match ? "" : "none";'
            '      if (match) shown += 1;'
            '    }});'
            '    counter.textContent = "Menampilkan " + shown + " dari " + total + " baris";'
            '  }});'
            '}})();'
            '</script>',
            input_id,
            count_id,
            total_rows,
            total_rows,
            table_id,
            mark_safe(''.join(str(r) for r in body_rows)),
            input_id,
            table_id,
            count_id,
        )
        return html

    raw_parameters_table.short_description = 'Visualisasi Raw Parameters'