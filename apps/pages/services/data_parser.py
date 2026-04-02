"""
Data Parser - Fungsi untuk parsing dan konversi data dari GenieACS.

Menyediakan fungsi untuk extract dan convert data TR-069 dari GenieACS response.
"""
import logging
import math

from django.utils import timezone

from .genieacs_client import OFFLINE_THRESHOLD

logger = logging.getLogger(__name__)


def parse_value(data, *keys):
    """
    Ambil _value dari nested dict GenieACS.
    
    Args:
        data: Dict data dari GenieACS
        *keys: Path keys untuk navigasi nested dict
    
    Contoh:
        parse_value(data, 'DeviceInfo', 'UpTime')
        parse_value(data, 'WANDevice', '1', 'WANConnectionDevice', '1')
    
    Return:
        Value dari _value field, atau None jika tidak ditemukan
    """
    try:
        current = data
        for key in keys:
            current = current[key]
        return current.get('_value')
    except (KeyError, TypeError, AttributeError):
        return None


def parse_ssid(igd, profile=None, wlan_index=1):
    """
    Ambil SSID WiFi dari path yang dikonfigurasi di profile, atau fallback ke default.
    
    Args:
        igd: InternetGatewayDevice dict dari GenieACS
        profile: DeviceParameterProfile instance (optional)
        wlan_index: Index WLAN (default: 1)
    
    Return:
        SSID string, atau empty string jika tidak ditemukan
    """
    if profile and profile.ssid_path:
        # Parse path dari profile dengan replace {index}
        path = profile.ssid_path.replace('{index}', str(wlan_index))
        parts = path.replace('InternetGatewayDevice.', '').split('.')
        if parts:
            val = parse_value(igd, *parts)
            if val:
                return val
    
    # Fallback ke default path (LANDevice.1.WLANConfiguration.{index}.SSID)
    ssid = parse_value(
        igd, 'LANDevice', '1', 'WLANConfiguration', str(wlan_index), 'SSID'
    )
    return ssid or ''


def convert_rx_power(raw_value):
    """
    Konversi RX Power dari raw integer ke dBm.
    
    Satuan raw: 0.1 uW → dBm = 10 * log10(raw / 10000)
    
    Args:
        raw_value: Raw RX Power value dari GenieACS
    
    Return:
        Float dBm, atau None jika tidak valid
    """
    try:
        val = int(raw_value)
        if val <= 0:
            return None
        return round(10 * math.log10(val / 10000), 2)
    except (TypeError, ValueError):
        return None


def parse_rx_power(igd, profile=None):
    """
    Ambil RX Power hanya dari path yang dikonfigurasi di DeviceParameterProfile.
    
    Karena RX Power adalah vendor-specific (X_CT-COM, X_HW, dll),
    fungsi ini TIDAK punya fallback ke path hardcoded.
    Admin HARUS mengkonfigurasi rx_power_path di profile untuk vendor tertentu.
    
    Args:
        igd: InternetGatewayDevice dict dari GenieACS
        profile: DeviceParameterProfile instance (REQUIRED untuk mendapat RX Power)
    
    Return:
        Float dBm, atau None jika profile tidak ada atau path tidak dikonfigurasi
    """
    if not profile or not profile.rx_power_path:
        # Tidak ada profile atau path belum dikonfigurasi
        return None
    
    # Parse path dari profile
    parts = profile.rx_power_path.replace('InternetGatewayDevice.', '').split('.')
    if parts:
        raw_value = parse_value(igd, *parts)
        return convert_rx_power(raw_value)
    
    return None


def parse_wan_ip(igd, profile=None):
    """
    Ambil WAN IP dari path yang dikonfigurasi di profile, atau fallback ke default.
    
    Args:
        igd: InternetGatewayDevice dict dari GenieACS
        profile: DeviceParameterProfile instance (optional)
    
    Return:
        IP address string, atau None jika tidak ditemukan
    """
    if profile and profile.wan_ip_path:
        # Parse path dari profile, contoh: InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.ExternalIPAddress
        parts = profile.wan_ip_path.replace('InternetGatewayDevice.', '').split('.')
        if parts:
            val = parse_value(igd, *parts)
            if val:
                return val
    
    # Fallback ke default path
    # Coba PPPoE dulu (WANConnectionDevice.1.WANPPPConnection.1)
    pppoe_ip = parse_value(
        igd, 'WANDevice', '1', 'WANConnectionDevice', '1', 'WANPPPConnection', '1', 'ExternalIPAddress'
    )
    if pppoe_ip:
        return pppoe_ip
    # Fallback WANIPConnection (WANConnectionDevice.2.WANIPConnection.1)
    return parse_value(
        igd, 'WANDevice', '1', 'WANConnectionDevice', '2', 'WANIPConnection', '1', 'ExternalIPAddress'
    )


def determine_status(last_inform_str):
    """
    Tentukan status online/offline berdasarkan _lastInform dari GenieACS.
    
    Args:
        last_inform_str: ISO 8601 timestamp string dari _lastInform
    
    Return:
        Tuple ('online'|'offline', datetime)
    """
    if isinstance(last_inform_str, dict):
        last_inform_str = last_inform_str.get('_value')

    if not last_inform_str:
        return 'offline', None

    try:
        # Parse ISO 8601 UTC dari GenieACS
        from datetime import datetime, timezone as dt_timezone
        from django.conf import settings

        last_inform = datetime.fromisoformat(
            last_inform_str.replace('Z', '+00:00')
        )

        if last_inform.tzinfo is None:
            last_inform = last_inform.replace(tzinfo=dt_timezone.utc)

        now_utc = datetime.now(dt_timezone.utc)
        delta = (now_utc - last_inform).total_seconds()

        last_inform_for_db = last_inform
        if not settings.USE_TZ:
            local_tz = timezone.get_default_timezone()
            last_inform_for_db = last_inform.astimezone(local_tz).replace(tzinfo=None)

        if delta <= OFFLINE_THRESHOLD:
            return 'online', last_inform_for_db
        else:
            return 'offline', last_inform_for_db
    except Exception as e:
        logger.error(f"Error parsing _lastInform '{last_inform_str}': {e}")
        return 'offline', None
