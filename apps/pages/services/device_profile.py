"""
Device Profile Management - Manajemen profil vendor device.

Menyediakan fungsi untuk identifikasi dan manajemen DeviceParameterProfile
berdasarkan OUI (Organizationally Unique Identifier) dan ProductClass.
"""
import logging
import json

from .genieacs_client import get_json

logger = logging.getLogger(__name__)


def parse_device_id(device_id):
    """
    Parse GenieACS device_id menjadi (oui, product_class, serial_number).
    
    Format device_id: OUI-ProductClass-SerialNumber
    
    Args:
        device_id: Device ID dari GenieACS
    
    Contoh:
        parse_device_id('48F8FF-FTTH-48F8FF1FD0B5')
        # Returns: ('48F8FF', 'FTTH', '48F8FF1FD0B5')
    
    Return:
        Tuple (oui, product_class, serial) atau (None, None, None) jika parsing gagal
    """
    if not device_id:
        return (None, None, None)
    
    parts = str(device_id).split('-', 2)
    if len(parts) >= 3:
        return (parts[0], parts[1], parts[2])
    elif len(parts) == 2:
        return (parts[0], parts[1], None)
    else:
        return (device_id, None, None)


def ensure_device_profile(device_id, raw_device_data=None):
    """
    Pastikan DeviceParameterProfile ada untuk OUI + ProductClass dari device_id.
    
    Jika belum ada, buat record baru dengan raw_parameters dari GenieACS.
    Fungsi ini mendukung auto-discovery vendor baru.
    
    Args:
        device_id: Device ID dari GenieACS
        raw_device_data: Full raw device data dari GenieACS (optional)
    
    Return:
        DeviceParameterProfile instance atau None jika parsing gagal
    """
    from ..models import DeviceParameterProfile

    oui, product_class, serial = parse_device_id(device_id)
    
    if not oui or not product_class:
        logger.warning(f"Gagal parsing device_id: {device_id}")
        return None

    def _fetch_full_raw(did):
        params = {'query': json.dumps({'_id': did})}
        data = get_json('devices', params=params)
        if not data:
            return None
        if isinstance(data, list) and data:
            return data[0]
        return None

    # Cek apakah profil sudah ada
    profile, created = DeviceParameterProfile.objects.get_or_create(
        oui=oui,
        product_class=product_class,
        defaults={
            # Simpan full raw jika tersedia, fallback ke raw_device_data yang ada.
            'raw_parameters': _fetch_full_raw(device_id) or raw_device_data or {},
        }
    )

    if created:
        logger.info(f"Auto-create DeviceParameterProfile: {oui}-{product_class}")
    elif not profile.raw_parameters:
        # Update raw_parameters jika masih kosong (utamakan full raw)
        profile.raw_parameters = _fetch_full_raw(device_id) or raw_device_data or {}
        profile.save(update_fields=['raw_parameters', 'updated_at'])
        logger.info(f"Update raw_parameters untuk profile: {oui}-{product_class}")

    return profile


def get_device_profile(device_id):
    """
    Ambil DeviceParameterProfile berdasarkan OUI + ProductClass dari device_id.
    
    Args:
        device_id: Device ID dari GenieACS
    
    Return:
        DeviceParameterProfile instance atau None jika tidak ditemukan
    """
    from ..models import DeviceParameterProfile
    
    oui, product_class, serial = parse_device_id(device_id)
    if not oui or not product_class:
        return None
    
    try:
        return DeviceParameterProfile.objects.get(oui=oui, product_class=product_class)
    except DeviceParameterProfile.DoesNotExist:
        return None


def refresh_device_profile_raw(device_id):
    """
    Force refresh raw_parameters profile dari full payload GenieACS.

    Cocok dipakai saat profile sudah ada tapi data raw perlu diperbarui,
    misalnya untuk identifikasi path virtual parameter tambahan.

    Return:
        tuple (success: bool, message: str)
    """
    from ..models import DeviceParameterProfile

    oui, product_class, _ = parse_device_id(device_id)
    if not oui or not product_class:
        return False, f"Format device_id tidak valid: {device_id}"

    params = {'query': json.dumps({'_id': device_id})}
    data = get_json('devices', params=params)
    if not data or not isinstance(data, list) or not data:
        return False, f"Device tidak ditemukan / gagal fetch dari GenieACS: {device_id}"

    full_raw = data[0]
    profile, _created = DeviceParameterProfile.objects.get_or_create(
        oui=oui,
        product_class=product_class,
        defaults={'raw_parameters': full_raw},
    )

    profile.raw_parameters = full_raw
    profile.save(update_fields=['raw_parameters', 'updated_at'])
    return True, f"Raw parameter profile diperbarui untuk {oui}-{product_class}."
