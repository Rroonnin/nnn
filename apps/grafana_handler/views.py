import pdb
from django.conf import settings
from django.shortcuts import render
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from datetime import datetime, timedelta, timezone

from apps.grafana_handler.services.grafana_service import GrafanaService
from apps.grafana_handler.services.bandwidth_query_builder import BandwidthQueryBuilder
from apps.grafana_handler.services.fetch_bandwidth_usage import fetch_bandwidth_usage, format_bandwidth

# Create your views here.
@login_required(login_url='/accounts/login/')
def fetch_usage_api(request):
    if request.method != "GET":
        return JsonResponse({"error": f"Method {request.method} not allowed"}, status=405)

    if not settings.GRAFANA_ENABLED:
        return JsonResponse({"error": "Grafana is disabled by configuration"}, status=503)
    
    group = request.GET.get("group", "mikrotik")
    host = request.GET.get("host")
    interface_name = request.GET.get("interface")
    direction = request.GET.get("direction")

    if not host or not interface_name or not direction:
        return JsonResponse({"error": "Missing parameters"}, status=400)
    
    try:
        response = fetch_bandwidth_usage(group, host, interface_name, direction)
        # Ambil data frame pertama
        frame = response["results"]["A"]["frames"][0]
        values = frame["data"]["values"]

        timestamps = values[0]
        bps_values = values[1]

        last_timestamp_ms = timestamps[-1]
        last_bps = bps_values[-1]


        # gunakan fungsi konversi satuan otomatis
        formatted = format_bandwidth(last_bps)
        

        return JsonResponse({
            "value": formatted,   # output teks langsung
            "bps_raw": last_bps,  # opsional, bisa dihapus
        }, safe=False)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=502)

def display_bandwidth(request):
    if not settings.GRAFANA_ENABLED:
        return render(request, 'grafana/display.html', {'url': '0', 'grafana_enabled': False})

    base_url = settings.GRAFANA_URL.rstrip('/')
    dashboard_slug = 'x'
    public_dashboard_uid = 'RPHGf7Mvz'
    public_dashboard_slug = 'all-bandwidth'
    url = '0'
    
    if not request.user.is_authenticated:
        url = (
            f"{base_url}/d/{public_dashboard_uid}/{public_dashboard_slug}"
            "?orgId=1&refresh=10s&kiosk"
        )
    elif request.user.profile.dashboard_uid and request.user.profile.view_panel_number != 0:
        url = (
            f"{base_url}/d-solo/{request.user.profile.dashboard_uid}/{dashboard_slug}"
            f"?orgId=1&panelId={request.user.profile.view_panel_number}&refresh=10s&kiosk"
        )

    return render(request, 'grafana/display.html', {'url': url, 'grafana_enabled': True})