"""
Device Query Operations - Query dan provisioning device dari GenieACS.

Menyediakan fungsi untuk mengambil data device dari GenieACS dan
melakukan provisioning device baru.
"""
import json
import logging
from urllib.parse import quote

from .genieacs_client import get_json, post_json, PROJECTION
from .data_parser import parse_value, determine_status, parse_ssid, parse_rx_power, parse_wan_ip
from .device_profile import ensure_device_profile, get_device_profile, parse_device_id

logger = logging.getLogger(__name__)


def _extract_value_by_path(igd, full_path):
    """Ambil nilai _value dari full path InternetGatewayDevice.*."""
    if not full_path:
        return None
    parts = full_path.replace('InternetGatewayDevice.', '').split('.')
    if not parts:
        return None
    return parse_value(igd, *parts)


def fetch_device_virtual_values(device_id, wlan_index=1):
    """
    Fetch nilai SSID, WAN IP, dan RX Power berdasarkan virtual path profile vendor.

    Hanya path yang sudah dikonfigurasi yang di-query ke GenieACS.
    Jika ada path kosong, fungsi tetap fetch untuk path yang tersedia.

    Return:
        tuple (success: bool, data: dict)
    """
    profile = get_device_profile(device_id)
    oui, product_class, _ = parse_device_id(device_id)

    if not profile:
        return False, {
            'error': (
                f'Virtual parameter profile untuk OUI={oui} ProductClass={product_class} '
                'belum terdaftar.'
            ),
            'missing_virtual_paths': ['ssid_path', 'wan_ip_path', 'rx_power_path'],
            'values': {},
        }

    try:
        wlan_index = int(wlan_index)
    except (TypeError, ValueError):
        wlan_index = 1

    path_map = {
        'ssid': (profile.ssid_path or '').replace('{index}', str(wlan_index)),
        'wan_ip': profile.wan_ip_path or '',
        'rx_power': profile.rx_power_path or '',
    }

    missing_virtual_paths = [
        f'{key}_path' for key, val in path_map.items() if not val
    ]

    configured_paths = [val for val in path_map.values() if val]
    if not configured_paths:
        return False, {
            'error': 'Semua virtual path masih kosong. Silakan konfigurasi di Django Admin.',
            'missing_virtual_paths': missing_virtual_paths,
            'values': {},
        }

    params = {
        'query': json.dumps({'_id': device_id}),
        'projection': ','.join(['_id'] + configured_paths),
    }
    data = get_json('devices', params=params)
    if not data:
        return False, {
            'error': 'Gagal fetch data device dari GenieACS.',
            'missing_virtual_paths': missing_virtual_paths,
            'values': {},
        }

    if len(data) == 0:
        return False, {
            'error': f'Device tidak ditemukan di GenieACS: {device_id}',
            'missing_virtual_paths': missing_virtual_paths,
            'values': {},
        }

    raw = data[0]
    igd = raw.get('InternetGatewayDevice', {})

    values = {
        'ssid': _extract_value_by_path(igd, path_map['ssid']) if path_map['ssid'] else None,
        'wan_ip': _extract_value_by_path(igd, path_map['wan_ip']) if path_map['wan_ip'] else None,
        'rx_power': None,
    }
    if path_map['rx_power']:
        values['rx_power'] = parse_rx_power(igd, profile=profile)

    return True, {
        'profile': {
            'oui': profile.oui,
            'product_class': profile.product_class,
        },
        'missing_virtual_paths': missing_virtual_paths,
        'values': values,
    }


def get_device(device_id):
    """
    Query satu device dari GenieACS berdasarkan device_id.
    
    Args:
        device_id: Device ID dari GenieACS
    
    Return:
        Dict hasil parse dengan keys: device_id, status, last_inform, uptime,
        software_version, wan_ip, rx_power, ssid
        Atau None jika gagal
    
    Side effect:
        Auto-create DeviceParameterProfile untuk kombinasi OUI + ProductClass baru
    """
    params = {
        'query': json.dumps({'_id': device_id}),
        'projection': PROJECTION,
    }
    data = get_json('devices', params=params)

    if not data:
        return None

    if len(data) == 0:
        logger.warning(f"Device tidak ditemukan di GenieACS: {device_id}")
        return None

    raw = data[0]
    igd = raw.get('InternetGatewayDevice', {})

    status, last_inform = determine_status(raw.get('_lastInform'))

    # Auto-register device profile (OUI + ProductClass)
    profile = ensure_device_profile(device_id, raw_device_data=raw)

    return {
        'device_id': raw.get('_id'),
        'status': status,
        'last_inform': last_inform,
        'uptime': parse_value(igd, 'DeviceInfo', 'UpTime'),
        'software_version': parse_value(igd, 'DeviceInfo', 'SoftwareVersion') or '',
        'wan_ip': parse_wan_ip(igd, profile=profile),
        'rx_power': parse_rx_power(igd, profile=profile),
        'ssid': parse_ssid(igd, profile=profile, wlan_index=1),
    }


def get_all_devices():
    """
    Query semua device dari GenieACS.
    
    Return:
        List of dict dengan struktur sama seperti get_device()
        Empty list jika gagal atau tidak ada device
    
    Side effect:
        Auto-create DeviceParameterProfile untuk kombinasi OUI + ProductClass baru
    
    Note:
        Fungsi ini hanya membaca data mentah dari GenieACS.
        Tidak mengubah state di database aplikasi.
    """
    params = {
        'projection': PROJECTION,
    }
    data = get_json('devices', params=params)

    if not data:
        return []

    results = []
    for raw in data:
        device_id = raw.get('_id')
        igd = raw.get('InternetGatewayDevice', {})
        status, last_inform = determine_status(raw.get('_lastInform'))
        
        # Auto-register device profile (OUI + ProductClass)
        profile = ensure_device_profile(device_id, raw_device_data=raw)
        
        results.append({
            'device_id': device_id,
            'status': status,
            'last_inform': last_inform,
            'uptime': parse_value(igd, 'DeviceInfo', 'UpTime'),
            'software_version': parse_value(igd, 'DeviceInfo', 'SoftwareVersion') or '',
            'wan_ip': parse_wan_ip(igd, profile=profile),
            'rx_power': parse_rx_power(igd, profile=profile),
            'ssid': parse_ssid(igd, profile=profile, wlan_index=1),
        })

    return results


def provision_device(device_id):
    """
    Kirim task getParameterValues ke GenieACS untuk fetch data lengkap device.
    
    Dipanggil sekali saat device pertama kali terdaftar untuk mengambil
    parameter-parameter standard dari device. Tidak include vendor-specific paths.
    
    Args:
        device_id: Device ID dari GenieACS
    
    Return:
        True jika berhasil, False jika gagal
    """
    encoded_device_id = quote(str(device_id), safe='')
    path = f"devices/{encoded_device_id}/tasks"
    
    payload = {
        "name": "getParameterValues",
        "parameterNames": [
            "InternetGatewayDevice.DeviceInfo.SoftwareVersion",
            "InternetGatewayDevice.DeviceInfo.UpTime",
            "InternetGatewayDevice.DeviceInfo.Manufacturer",
            "InternetGatewayDevice.DeviceInfo.ModelName",
            "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.ExternalIPAddress",
            "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.2.WANIPConnection.1.ExternalIPAddress",
            "InternetGatewayDevice.ManagementServer.PeriodicInformInterval",
        ]
    }
    
    success, response = post_json(
        path,
        payload,
        params={'timeout': 30, 'connection_request': ''},
        timeout=35,
    )
    
    if success:
        logger.info(f"Provision OK: {device_id}")
    else:
        logger.error(f"Provision gagal: {device_id} - {response.get('error', 'Unknown error')}")
    
    return success
