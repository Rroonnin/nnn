"""
GenieACS Client - Low-level HTTP API interactions.

Menyediakan fungsi dasar untuk komunikasi dengan GenieACS NBI API.
"""
import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


# --- Konfigurasi GenieACS ---
GENIEACS_BASE_URL = getattr(
    settings,
    'GENIEACS_BASE_URL',
    f"{getattr(settings, 'GENIEACS_HOST', 'http://localhost')}:{getattr(settings, 'GENIEACS_PORT', 7557)}"
).rstrip('/')
OFFLINE_THRESHOLD = int(getattr(settings, 'GENIEACS_OFFLINE_THRESHOLD', 600))  # detik

# Field yang diambil dari GenieACS untuk query device
# Hanya field standard/universal, tidak ada vendor-specific paths
PROJECTION = ','.join([
    '_id',
    '_lastInform',
    'InternetGatewayDevice.DeviceInfo.UpTime',
    'InternetGatewayDevice.DeviceInfo.SoftwareVersion',
    # WAN IP via PPPoE (paling umum di ONT)
    'InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.ExternalIPAddress',
    # WAN IP via DHCP/Static fallback
    'InternetGatewayDevice.WANDevice.1.WANConnectionDevice.2.WANIPConnection.1.ExternalIPAddress',
    # WiFi SSID (standard path)
    'InternetGatewayDevice.LANDevice.1.WLANConfiguration.1.SSID',
])


def get_json(path, params=None, timeout=10):
    """
    HTTP GET request ke GenieACS NBI API.
    
    Args:
        path: Endpoint path (tanpa base URL), contoh: 'devices'
        params: Query parameters (dict)
        timeout: Request timeout dalam detik
    
    Return:
        JSON response sebagai dict/list, atau None jika gagal
    """
    url = f"{GENIEACS_BASE_URL}/{path}"
    try:
        response = requests.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.ConnectionError:
        logger.error(f"GenieACS tidak dapat dihubungi: {url}")
    except requests.exceptions.Timeout:
        logger.error(f"GenieACS timeout: {url}")
    except requests.exceptions.HTTPError as e:
        logger.error(f"GenieACS HTTP error: {e}")
    except Exception as e:
        logger.error(f"GenieACS unexpected error: {e}")
    return None


def post_json(path, payload, params=None, timeout=35):
    """
    HTTP POST request ke GenieACS NBI API.
    
    Args:
        path: Endpoint path (tanpa base URL)
        payload: Request body (dict)
        params: Query parameters (dict)
        timeout: Request timeout dalam detik
    
    Return:
        Tuple (success: bool, response: dict)
    """
    url = f"{GENIEACS_BASE_URL}/{path}"
    try:
        response = requests.post(
            url,
            params=params,
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        try:
            body = response.json()
        except ValueError:
            body = {'raw': response.text}
        return True, body
    except requests.exceptions.ConnectionError:
        msg = f"GenieACS tidak dapat dihubungi: {url}"
        logger.error(msg)
        return False, {'error': msg}
    except requests.exceptions.Timeout:
        msg = f"GenieACS timeout: {url}"
        logger.error(msg)
        return False, {'error': msg}
    except requests.exceptions.HTTPError as e:
        msg = f"GenieACS HTTP error {e}: {url}"
        logger.error(msg)
        return False, {'error': msg}
    except Exception as e:
        msg = f"GenieACS unexpected error {e}: {url}"
        logger.error(msg)
        return False, {'error': msg}
