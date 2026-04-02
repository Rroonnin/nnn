import logging
from datetime import timedelta
from urllib.parse import quote

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

# --- Konfigurasi (dari settings.py) ---
GENIEACS_BASE_URL = getattr(
    settings,
    'GENIEACS_BASE_URL',
    f"{getattr(settings, 'GENIEACS_HOST', 'http://localhost')}:{getattr(settings, 'GENIEACS_PORT', 7557)}"
).rstrip('/')
OFFLINE_THRESHOLD = int(getattr(settings, 'GENIEACS_OFFLINE_THRESHOLD', 600))  # detik

# Field yang diambil dari GenieACS
PROJECTION = ','.join([
    '_id',
    '_lastInform',
    'InternetGatewayDevice.DeviceInfo.UpTime',
    'InternetGatewayDevice.DeviceInfo.SoftwareVersion',
    # WAN IP via PPPoE (paling umum di ONT)
    'InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.ExternalIPAddress',
    # WAN IP via DHCP/Static fallback
    'InternetGatewayDevice.WANDevice.1.WANConnectionDevice.2.WANIPConnection.1.ExternalIPAddress',
    # Sinyal optik EPON (vendor CT-COM/ZTE)
    'InternetGatewayDevice.WANDevice.1.X_CT-COM_EponInterfaceConfig.RXPower',
    'InternetGatewayDevice.WANDevice.1.X_CT-COM_EponInterfaceConfig.TXPower',
    'InternetGatewayDevice.WANDevice.1.X_CT-COM_EponInterfaceConfig.TransceiverTemperature',
])


def _get(path, params=None, timeout=10):
    """Helper HTTP GET ke GenieACS NBI."""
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


def _parse_value(data, *keys):
    """
    Ambil _value dari nested dict GenieACS.
    Contoh: _parse_value(data, 'DeviceInfo', 'UpTime')
    """
    try:
        current = data
        for key in keys:
            current = current[key]
        return current.get('_value')
    except (KeyError, TypeError, AttributeError):
        return None


def parse_device_id(device_id):
    """
    Parse GenieACS device_id menjadi (oui, product_class, serial_number).
    Format: OUI-ProductClass-SerialNumber
    Contoh: 48F8FF-FTTH-48F8FF1FD0B5 → ('48F8FF', 'FTTH', '48F8FF1FD0B5')

    Return: tuple (oui, product_class, serial) atau (None, None, None) jika parsing gagal.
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

    Return: DeviceParameterProfile instance atau None jika parsing gagal.
    """
    from .models import DeviceParameterProfile

    oui, product_class, serial = parse_device_id(device_id)
    
    if not oui or not product_class:
        logger.warning(f"Gagal parsing device_id: {device_id}")
        return None

    # Cek apakah profil sudah ada
    profile, created = DeviceParameterProfile.objects.get_or_create(
        oui=oui,
        product_class=product_class,
        defaults={
            'raw_parameters': raw_device_data or {},
        }
    )

    if created:
        logger.info(f"Auto-create DeviceParameterProfile: {oui}-{product_class}")
    elif raw_device_data and not profile.raw_parameters:
        # Update raw_parameters jika masih kosong
        profile.raw_parameters = raw_device_data
        profile.save(update_fields=['raw_parameters', 'updated_at'])
        logger.info(f"Update raw_parameters untuk profile: {oui}-{product_class}")

    return profile


def _parse_ssid(igd, profile=None, wlan_index=1):
    """
    Ambil SSID WiFi dari path yang dikonfigurasi di profile, atau fallback ke default.
    """
    if profile and profile.ssid_path:
        # Parse path dari profile dengan replace {index}
        path = profile.ssid_path.replace('{index}', str(wlan_index))
        parts = path.replace('InternetGatewayDevice.', '').split('.')
        if parts:
            val = _parse_value(igd, *parts)
            if val:
                return val
    
    # Fallback ke default path (LANDevice.1.WLANConfiguration.{index}.SSID)
    ssid = _parse_value(
        igd, 'LANDevice', '1', 'WLANConfiguration', str(wlan_index), 'SSID'
    )
    return ssid or ''


def _parse_rx_power(igd, profile=None):
    """
    Ambil RX Power dari path yang dikonfigurasi di profile, atau fallback ke default.
    """
    raw_value = None
    
    if profile and profile.rx_power_path:
        # Parse path dari profile
        parts = profile.rx_power_path.replace('InternetGatewayDevice.', '').split('.')
        if parts:
            raw_value = _parse_value(igd, *parts)
    
    # Fallback ke default path (X_CT-COM_EponInterfaceConfig.RXPower)
    if raw_value is None:
        epon = (igd.get('WANDevice', {}).get('1', {})
                   .get('X_CT-COM_EponInterfaceConfig', {}))
        raw_value = _parse_value(epon, 'RXPower')
    
    return _convert_rx_power(raw_value)


def _convert_rx_power(raw_value):
    """
    Konversi RX Power dari raw integer ke dBm.
    Satuan raw: 0.1 uW → dBm = 10 * log10(raw / 10000)
    Return float dBm, atau None jika tidak valid.
    """
    import math
    try:
        val = int(raw_value)
        if val <= 0:
            return None
        return round(10 * math.log10(val / 10000), 2)
    except (TypeError, ValueError):
        return None


def _parse_wan_ip(igd, profile=None):
    """
    Ambil WAN IP dari path yang dikonfigurasi di profile, atau fallback ke default.
    """
    if profile and profile.wan_ip_path:
        # Parse path dari profile, contoh: InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.ExternalIPAddress
        parts = profile.wan_ip_path.replace('InternetGatewayDevice.', '').split('.')
        if parts:
            val = _parse_value(igd, *parts)
            if val:
                return val
    
    # Fallback ke default path
    # Coba PPPoE dulu (WANConnectionDevice.1.WANPPPConnection.1)
    pppoe_ip = _parse_value(
        igd, 'WANDevice', '1', 'WANConnectionDevice', '1', 'WANPPPConnection', '1', 'ExternalIPAddress'
    )
    if pppoe_ip:
        return pppoe_ip
    # Fallback WANIPConnection (WANConnectionDevice.2.WANIPConnection.1)
    return _parse_value(
        igd, 'WANDevice', '1', 'WANConnectionDevice', '2', 'WANIPConnection', '1', 'ExternalIPAddress'
    )


def _determine_status(last_inform_str):
    """
    Tentukan status online/offline berdasarkan _lastInform.
    Return: ('online'|'offline', datetime)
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


def provision_device(device_id):
    """
    Kirim task getParameterValues ke GenieACS untuk fetch data lengkap device.
    Dipanggil sekali saat device pertama kali terdaftar.
    Return: True jika berhasil, False jika gagal.
    """
    import json
    encoded_device_id = quote(str(device_id), safe='')
    url = f"{GENIEACS_BASE_URL}/devices/{encoded_device_id}/tasks"
    payload = {
        "name": "getParameterValues",
        "parameterNames": [
            "InternetGatewayDevice.DeviceInfo.SoftwareVersion",
            "InternetGatewayDevice.DeviceInfo.UpTime",
            "InternetGatewayDevice.DeviceInfo.Manufacturer",
            "InternetGatewayDevice.DeviceInfo.ModelName",
            "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.ExternalIPAddress",
            "InternetGatewayDevice.WANDevice.1.WANConnectionDevice.2.WANIPConnection.1.ExternalIPAddress",
            "InternetGatewayDevice.WANDevice.1.X_CT-COM_EponInterfaceConfig.RXPower",
            "InternetGatewayDevice.WANDevice.1.X_CT-COM_EponInterfaceConfig.TXPower",
            "InternetGatewayDevice.WANDevice.1.X_CT-COM_EponInterfaceConfig.TransceiverTemperature",
            "InternetGatewayDevice.ManagementServer.PeriodicInformInterval",
        ]
    }
    try:
        response = requests.post(
            url,
            params={'timeout': 30, 'connection_request': ''},
            json=payload,
            timeout=35,
        )
        response.raise_for_status()
        logger.info(f"Provision OK: {device_id}")
        return True
    except requests.exceptions.ConnectionError:
        logger.error(f"Provision gagal - GenieACS tidak dapat dihubungi: {device_id}")
    except requests.exceptions.Timeout:
        logger.error(f"Provision gagal - timeout: {device_id}")
    except requests.exceptions.HTTPError as e:
        logger.error(f"Provision gagal - HTTP error {e}: {device_id}")
    except Exception as e:
        logger.error(f"Provision gagal - unexpected error {e}: {device_id}")
    return False


def get_device_profile(device_id):
    """
    Ambil DeviceParameterProfile berdasarkan OUI + ProductClass dari device_id.
    
    Return: DeviceParameterProfile instance atau None jika tidak ditemukan.
    """
    from .models import DeviceParameterProfile
    
    oui, product_class, serial = parse_device_id(device_id)
    if not oui or not product_class:
        return None
    
    try:
        return DeviceParameterProfile.objects.get(oui=oui, product_class=product_class)
    except DeviceParameterProfile.DoesNotExist:
        return None


def queue_wifi_credentials_update(device_id, ssid=None, password=None, wlan_index=1):
    """
    Queue task `setParameterValues` ke GenieACS untuk update SSID/password ONT.
    Menggunakan virtual parameter dari DeviceParameterProfile.

    Return: tuple (success: bool, data: dict)
    """
    encoded_device_id = quote(str(device_id), safe='')
    url = f"{GENIEACS_BASE_URL}/devices/{encoded_device_id}/tasks"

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
        for path in password_paths:
            path = path.replace('{index}', str(wlan_index))
            parameter_values.append([path, password, 'xsd:string'])

    payload = {
        'name': 'setParameterValues',
        'parameterValues': parameter_values,
    }

    try:
        response = requests.post(
            url,
            params={'timeout': 30, 'connection_request': ''},
            json=payload,
            timeout=35,
        )
        response.raise_for_status()
        try:
            body = response.json()
        except ValueError:
            body = {'raw': response.text}

        logger.info(f"Queue set SSID/password OK: {device_id}")
        return True, {
            'device_id': device_id,
            'payload': payload,
            'response': body,
        }
    except requests.exceptions.ConnectionError:
        msg = f"Queue set SSID/password gagal - GenieACS tidak dapat dihubungi: {device_id}"
        logger.error(msg)
        return False, {'error': msg}
    except requests.exceptions.Timeout:
        msg = f"Queue set SSID/password gagal - timeout: {device_id}"
        logger.error(msg)
        return False, {'error': msg}
    except requests.exceptions.HTTPError as e:
        msg = f"Queue set SSID/password gagal - HTTP error {e}: {device_id}"
        logger.error(msg)
        return False, {'error': msg}
    except Exception as e:
        msg = f"Queue set SSID/password gagal - unexpected error {e}: {device_id}"
        logger.error(msg)
        return False, {'error': msg}


def update_ont_wifi_credentials(internet_point, ssid=None, password=None, wlan_index=1):
    """
    Helper level aplikasi untuk update kredensial WiFi ONT berbasis InternetPoint.

    Hanya berlaku untuk InternetPoint dengan monitoring_method='tr069' dan
    genieacs_device_id terisi.

    Return: tuple (success: bool, data: dict)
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


def get_device(device_id):
    """
    Query satu device dari GenieACS berdasarkan device_id.
    Return dict hasil parse, atau None jika gagal.
    
    Side effect: Auto-create DeviceParameterProfile untuk kombinasi OUI + ProductClass
    baru dengan raw parameter dari GenieACS.
    """
    import json
    params = {
        'query': json.dumps({'_id': device_id}),
        'projection': PROJECTION,
    }
    data = _get('devices', params=params)

    if not data:
        return None

    if len(data) == 0:
        logger.warning(f"Device tidak ditemukan di GenieACS: {device_id}")
        return None

    raw = data[0]
    igd = raw.get('InternetGatewayDevice', {})

    status, last_inform = _determine_status(raw.get('_lastInform'))

    # Auto-register device profile (OUI + ProductClass)
    profile = ensure_device_profile(device_id, raw_device_data=raw)

    return {
        'device_id': raw.get('_id'),
        'status': status,
        'last_inform': last_inform,
        'uptime': _parse_value(igd, 'DeviceInfo', 'UpTime'),
        'software_version': _parse_value(igd, 'DeviceInfo', 'SoftwareVersion') or '',
        'wan_ip': _parse_wan_ip(igd, profile=profile),
        'rx_power': _parse_rx_power(igd, profile=profile),
        'ssid': _parse_ssid(igd, profile=profile, wlan_index=1),
    }


def get_all_devices():
    """
    Query semua device dari GenieACS.
    Return list of dict hasil parse.

    Dicatat bahwa fungsi ini hanya membaca data mentah dari GenieACS.  Tidak
    mengubah state di database aplikasi.
    
    Side effect: Auto-create DeviceParameterProfile untuk kombinasi OUI + ProductClass
    baru dengan raw parameter dari GenieACS.
    """
    import json
    params = {
        'projection': PROJECTION,
    }
    data = _get('devices', params=params)

    if not data:
        return []

    results = []
    for raw in data:
        device_id = raw.get('_id')
        igd = raw.get('InternetGatewayDevice', {})
        status, last_inform = _determine_status(raw.get('_lastInform'))
        
        # Auto-register device profile (OUI + ProductClass)
        profile = ensure_device_profile(device_id, raw_device_data=raw)
        
        results.append({
            'device_id': device_id,
            'status': status,
            'last_inform': last_inform,
            'uptime': _parse_value(igd, 'DeviceInfo', 'UpTime'),
            'software_version': _parse_value(igd, 'DeviceInfo', 'SoftwareVersion') or '',
            'wan_ip': _parse_wan_ip(igd, profile=profile),
            'rx_power': _parse_rx_power(igd, profile=profile),
            'ssid': _parse_ssid(igd, profile=profile, wlan_index=1),
        })

    return results


def sync_device_status(internet_point):
    """
    Sync status satu InternetPoint dari GenieACS.
    Hanya jalan kalau monitoring_method == 'tr069' dan genieacs_device_id terisi.

    Return: True jika berhasil, False jika gagal.
    """
    if internet_point.monitoring_method != 'tr069':
        logger.debug(f"Skip {internet_point.name}: monitoring_method bukan tr069")
        return False

    if not internet_point.genieacs_device_id:
        logger.warning(f"Skip {internet_point.name}: genieacs_device_id kosong")
        return False

    device_data = get_device(internet_point.genieacs_device_id)

    now = timezone.now()

    if device_data is None:
        # GenieACS tidak bisa dihubungi atau device tidak ditemukan
        internet_point.status = 'unknown'
        internet_point.last_checked = now
        internet_point.save(update_fields=['status', 'last_checked'])
        return False

    # Update field dari hasil query
    internet_point.status = device_data['status']
    internet_point.last_checked = now

    if device_data['last_inform']:
        internet_point.last_seen = device_data['last_inform']

    if device_data['uptime'] is not None:
        internet_point.uptime = device_data['uptime']

    if device_data['software_version']:
        internet_point.software_version = device_data['software_version']

    if device_data['wan_ip']:
        internet_point.wan_ip = device_data['wan_ip']

    if device_data['rx_power'] is not None:
        internet_point.rx_power = device_data['rx_power']

    if device_data.get('ssid'):
        internet_point.ssid = device_data['ssid']

    internet_point.save(update_fields=[
        'status',
        'last_checked',
        'last_seen',
        'uptime',
        'software_version',
        'wan_ip',
        'rx_power',
        'ssid',
    ])

    logger.info(f"Sync OK: {internet_point.name} → {device_data['status']}")
    return True


def import_tr069_devices(create_missing=True):
    """
    Ambil daftar semua device dari GenieACS lalu buat `InternetPoint` baru untuk
    setiap device yang belum terdaftar di database.

    InternetPoint dibuat dengan latitude/longitude = 0.0 dan nama sama dengan
    `genieacs_device_id`.  Record baru akan otomatis memicu signal provisioning
    sehingga data teknis akan diambil dari GenieACS selanjutnya.

    Parameter:
    * create_missing: jika False, fungsi hanya menghitung dan mengembalikan
      jumlah perangkat baru tanpa membuat object.

    Return: tuple (created_count, skipped_count)
    """
    from .models import InternetPoint

    all_devices = get_all_devices()
    if not all_devices:
        return (0, 0)

    existing_ids = set(
        InternetPoint.objects.filter(monitoring_method='tr069')
        .values_list('genieacs_device_id', flat=True)
    )

    created = skipped = 0
    now = timezone.now()
    for data in all_devices:
        did = data['device_id']
        if did in existing_ids:
            skipped += 1
            continue
        if create_missing:
            # latitude/longitude required by model, gunakan 0.0 sebagai placeholder
            InternetPoint.objects.create(
                name=did,
                latitude=0.0,
                longitude=0.0,
                monitoring_method='tr069',
                point_type='ont',
                genieacs_device_id=did,
                status=data.get('status', 'unknown'),
                last_seen=data.get('last_inform'),
                last_checked=now,
                uptime=data.get('uptime'),
                software_version=data.get('software_version') or '',
                wan_ip=data.get('wan_ip') or None,
                rx_power=data.get('rx_power'),
            )
            logger.info(f"Auto-create InternetPoint untuk device {did}")
        created += 1
    return (created, skipped)


def sync_all_tr069_points(create_missing=False):
    """
    Sync semua InternetPoint yang monitoring_method == 'tr069'.
    Lebih efisien karena hanya 1x query ke GenieACS untuk semua device.

    Jika `create_missing` True, fungsi akan memanggil
    :func:`import_tr069_devices` sebelum melakukan sinkronisasi sehingga semua
    device yang baru muncul di GenieACS tetapi belum ada di database akan
    otomatis ditambahkan.

    Return: dict {'success': int, 'failed': int, 'skipped': int}
    """
    from .models import InternetPoint

    # Opsional: tambahkan device yang belum ada ke tabel InternetPoint
    if create_missing:
        created, skipped = import_tr069_devices(create_missing=True)
        logger.info(f"sync_all_tr069_points: import_tr069_devices -> {created} dibuat, {skipped} dilewati")

    # Ambil semua device sekaligus dari GenieACS
    all_devices = get_all_devices()

    if not all_devices:
        logger.error("sync_all_tr069_points: gagal ambil data dari GenieACS")
        return {'success': 0, 'failed': 0, 'skipped': 0}

    # Buat dict untuk lookup cepat: device_id → data
    device_map = {d['device_id']: d for d in all_devices}

    # Ambil semua InternetPoint yang perlu di-sync
    points = InternetPoint.objects.filter(
        monitoring_method='tr069',
        genieacs_device_id__isnull=False,
    ).exclude(genieacs_device_id='')

    now = timezone.now()
    success = failed = skipped = 0

    for point in points:
        device_data = device_map.get(point.genieacs_device_id)

        if device_data is None:
            # Device terdaftar di Django tapi tidak ada di GenieACS
            logger.warning(f"{point.name}: device_id '{point.genieacs_device_id}' tidak ditemukan di GenieACS")
            point.status = 'unknown'
            point.last_checked = now
            point.save(update_fields=['status', 'last_checked'])
            skipped += 1
            continue

        point.status = device_data['status']
        point.last_checked = now

        if device_data['last_inform']:
            point.last_seen = device_data['last_inform']
        if device_data['uptime'] is not None:
            point.uptime = device_data['uptime']
        if device_data['software_version']:
            point.software_version = device_data['software_version']
        if device_data['wan_ip']:
            point.wan_ip = device_data['wan_ip']

        if device_data['rx_power'] is not None:
            point.rx_power = device_data['rx_power']

        if device_data.get('ssid'):
            point.ssid = device_data['ssid']

        point.save(update_fields=[
            'status', 'last_checked', 'last_seen',
            'uptime', 'software_version', 'wan_ip', 'rx_power', 'ssid',
        ])
        success += 1

    logger.info(f"sync_all_tr069_points selesai: {success} sukses, {failed} gagal, {skipped} skip")
    return {'success': success, 'failed': failed, 'skipped': skipped}