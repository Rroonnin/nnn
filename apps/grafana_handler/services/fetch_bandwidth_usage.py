from django.http import JsonResponse
from apps.grafana_handler.services.grafana_service import GrafanaService
from apps.grafana_handler.services.bandwidth_query_builder import BandwidthQueryBuilder

def fetch_bandwidth_usage(group, host, interface_name, direction):
    builder = BandwidthQueryBuilder(
        group=group,
        host=host,
        interface_name=interface_name,
        direction=direction
    )
    payload = builder.build()
    response = GrafanaService().query(payload)
    return response

def format_bandwidth(bps: float) -> str:
    if bps >= 1_000_000_000:
        return f"{bps / 1_000_000_000:.2f} Gbps"
    elif bps >= 1_000_000:
        return f"{bps / 1_000_000:.2f} Mbps"
    elif bps >= 1_000:
        return f"{bps / 1_000:.2f} Kbps"
    else:
        return f"{bps:.0f} bps"