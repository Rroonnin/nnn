"""
GenieACS Services - TR-069 Device Management.

Modular services untuk integrasi dengan GenieACS (TR-069 ACS).

Struktur:
- genieacs_client: Low-level HTTP API client
- data_parser: Data parsing & conversion functions
- device_profile: Device vendor profile management (OUI+ProductClass)
- device_query: Device query operations
- wifi_management: WiFi credential update operations
- sync_operations: Device status synchronization

Public API:
Fungsi-fungsi di bawah dapat di-import langsung dari package ini:

    from apps.pages.services import (
        get_device,
        sync_device_status,
        update_ont_wifi_credentials,
    )
"""

# Device Query Operations
from .device_query import (
    get_device,
    get_all_devices,
    provision_device,
    fetch_device_virtual_values,
)

# WiFi Management
from .wifi_management import (
    queue_wifi_credentials_update,
    update_ont_wifi_credentials,
)

# Sync Operations
from .sync_operations import (
    sync_device_status,
    import_tr069_devices,
    sync_all_tr069_points,
    fetch_and_sync_virtual_fields,
)

# Device Profile Management (untuk advanced usage)
from .device_profile import (
    parse_device_id,
    ensure_device_profile,
    get_device_profile,
    refresh_device_profile_raw,
)

# Data Parser (untuk advanced usage)
from .data_parser import (
    parse_value,
    parse_ssid,
    parse_rx_power,
    parse_wan_ip,
    determine_status,
)

# GenieACS Client (untuk advanced usage)
from .genieacs_client import (
    GENIEACS_BASE_URL,
    OFFLINE_THRESHOLD,
    PROJECTION,
    get_json,
    post_json,
)


__all__ = [
    # Device Query
    'get_device',
    'get_all_devices',
    'provision_device',
    'fetch_device_virtual_values',
    
    # WiFi Management
    'queue_wifi_credentials_update',
    'update_ont_wifi_credentials',
    
    # Sync Operations
    'sync_device_status',
    'import_tr069_devices',
    'sync_all_tr069_points',
    'fetch_and_sync_virtual_fields',
    
    # Device Profile
    'parse_device_id',
    'ensure_device_profile',
    'get_device_profile',
    'refresh_device_profile_raw',
    
    # Data Parser
    'parse_value',
    'parse_ssid',
    'parse_rx_power',
    'parse_wan_ip',
    'determine_status',
    
    # GenieACS Client
    'GENIEACS_BASE_URL',
    'OFFLINE_THRESHOLD',
    'PROJECTION',
    'get_json',
    'post_json',
]
