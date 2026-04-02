"""
WiFi Management - Update kredensial WiFi ONT via TR-069.

Menyediakan fungsi untuk mengubah SSID dan password WiFi pada device ONT
melalui GenieACS setParameterValues task.
"""
import logging
from urllib.parse import quote

from .genieacs_client import post_json
from .device_profile import parse_device_id, get_device_profile

logger = logging.getLogger(__name__)


def queue_wifi_credentials_update(device_id, ssid=None, password=None, wlan_index=1):
    """
    Queue task setParameterValues ke GenieACS untuk update SSID/password ONT.
    
    Menggunakan virtual parameter dari DeviceParameterProfile berdasarkan
    OUI + ProductClass device. Jika profile belum dikonfigurasi, akan return error.
    
    Args:
        device_id: Device ID dari GenieACS
        ssid: SSID baru (optional jika password diisi)
        password: Password WiFi baru (optional jika ssid diisi)
        wlan_index: Index WLAN interface (default: 1)
    
    Return:
        Tuple (success: bool, data: dict)
        - success: True jika task berhasil di-queue
        - data: Response dari GenieACS atau error message
    """
    encoded_device_id = quote(str(device_id), safe='')
    task_path = f"devices/{encoded_device_id}/tasks"

    if not ssid and not password:
        return False, {'error': 'SSID atau password harus diisi.'}

    try:
        wlan_index = int(wlan_index)
    except (TypeError, ValueError):
        return False, {'error': 'wlan_index harus berupa angka.'}

    if wlan_index < 1:
        return False, {'error': 'wlan_index minimal 1.'}

    # Ambil profile device
    profile = get_device_profile(device_id)
    if not profile:
        oui, product_class, _ = parse_device_id(device_id)
        return False, {
            'error': f'Virtual parameter untuk OUI={oui} ProductClass={product_class} belum terdaftar. '
                     f'Silakan daftarkan terlebih dahulu di Django Admin → Device Parameter Profiles.'
        }
    
    # Validasi profile memiliki path WiFi
    if not profile.has_wifi_profile:
        return False, {
            'error': f'Path SSID dan Password untuk {profile.oui}-{profile.product_class} belum dikonfigurasi. '
                     f'Silakan lengkapi di Django Admin.'
        }

    parameter_values = []
    if ssid and profile.ssid_path:
        # Replace {index} dengan wlan_index jika ada
        ssid_path = profile.ssid_path.replace('{index}', str(wlan_index))
        parameter_values.append([ssid_path, ssid, 'xsd:string'])
    
    if password and profile.password_path:
        # Password path bisa multiple (semicolon separated)
        password_paths = [p.strip() for p in profile.password_path.split(';') if p.strip()]
        for password_path in password_paths:
            resolved_password_path = password_path.replace('{index}', str(wlan_index))
            parameter_values.append([resolved_password_path, password, 'xsd:string'])

    payload = {
        'name': 'setParameterValues',
        'parameterValues': parameter_values,
    }

    success, response = post_json(
        task_path,
        payload,
        params={'timeout': 30, 'connection_request': ''},
        timeout=35,
    )
    
    if success:
        logger.info(f"Queue set SSID/password OK: {device_id}")
        return True, {
            'device_id': device_id,
            'payload': payload,
            'response': response,
        }
    else:
        logger.error(f"Queue set SSID/password gagal: {device_id} - {response.get('error', 'Unknown error')}")
        return False, response


def update_ont_wifi_credentials(internet_point, ssid=None, password=None, wlan_index=1):
    """
    Helper level aplikasi untuk update kredensial WiFi ONT berbasis InternetPoint.
    
    Wrapper yang menerima InternetPoint object dan melakukan validasi
    sebelum memanggil queue_wifi_credentials_update().
    
    Args:
        internet_point: InternetPoint model instance
        ssid: SSID baru (optional)
        password: Password WiFi baru (optional)
        wlan_index: Index WLAN interface (default: 1)
    
    Return:
        Tuple (success: bool, data: dict)
    
    Note:
        Hanya berlaku untuk InternetPoint dengan monitoring_method='tr069' dan
        genieacs_device_id terisi.
    """
    if internet_point.monitoring_method != 'tr069':
        return False, {
            'error': f"{internet_point.name} bukan device TR-069.",
        }

    if not internet_point.genieacs_device_id:
        return False, {
            'error': f"{internet_point.name} tidak memiliki genieacs_device_id.",
        }

    return queue_wifi_credentials_update(
        device_id=internet_point.genieacs_device_id,
        ssid=ssid,
        password=password,
        wlan_index=wlan_index,
    )
