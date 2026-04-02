"""
Sync Operations - Sinkronisasi status device antara GenieACS dan database.

Menyediakan fungsi untuk sync status device dari GenieACS ke model InternetPoint,
import device baru, dan bulk sync semua TR-069 devices.
"""
import logging

from django.utils import timezone

from .device_query import get_device, get_all_devices, fetch_device_virtual_values

logger = logging.getLogger(__name__)


def fetch_and_sync_virtual_fields(internet_point, wlan_index=1):
    """
    Fetch SSID/WAN IP/RX Power berdasarkan virtual path profile, lalu simpan ke InternetPoint.

    Jika ada virtual path yang belum diisi, fungsi tetap fetch path yang tersedia
    dan mengembalikan error berisi daftar path yang belum lengkap.

    Return:
        tuple (success: bool, data: dict)
    """
    if internet_point.monitoring_method != 'tr069':
        return False, {'error': f"{internet_point.name} bukan device TR-069."}

    if not internet_point.genieacs_device_id:
        return False, {'error': f"{internet_point.name} tidak memiliki genieacs_device_id."}

    ok, data = fetch_device_virtual_values(
        device_id=internet_point.genieacs_device_id,
        wlan_index=wlan_index,
    )
    if not ok:
        return False, data

    values = data.get('values', {})
    update_fields = []

    if values.get('ssid'):
        internet_point.ssid = values['ssid']
        update_fields.append('ssid')

    if values.get('wan_ip'):
        internet_point.wan_ip = values['wan_ip']
        update_fields.append('wan_ip')

    if values.get('rx_power') is not None:
        internet_point.rx_power = values['rx_power']
        update_fields.append('rx_power')

    internet_point.last_checked = timezone.now()
    update_fields.append('last_checked')

    internet_point.save(update_fields=update_fields)

    missing = data.get('missing_virtual_paths') or []
    if missing:
        return False, {
            'error': 'Virtual parameter path belum diisi: ' + ', '.join(missing),
            'missing_virtual_paths': missing,
            'updated_fields': update_fields,
            'values': values,
        }

    return True, {
        'message': 'Fetch data device berhasil.',
        'updated_fields': update_fields,
        'values': values,
    }


def sync_device_status(internet_point):
    """
    Sync status satu InternetPoint dari GenieACS.
    
    Mengambil data terbaru dari GenieACS dan update field-field di InternetPoint:
    - status (online/offline/unknown)
    - last_seen, last_checked
    - uptime, software_version
    - wan_ip, rx_power, ssid
    
    Args:
        internet_point: InternetPoint model instance
    
    Return:
        True jika berhasil sync, False jika gagal atau skip
    
    Note:
        Hanya jalan kalau monitoring_method == 'tr069' dan genieacs_device_id terisi.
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
    Ambil daftar semua device dari GenieACS lalu buat InternetPoint baru untuk
    setiap device yang belum terdaftar di database.
    
    InternetPoint dibuat dengan:
    - latitude/longitude = 0.0 (placeholder, perlu di-update manual)
    - name = genieacs_device_id
    - monitoring_method = 'tr069'
    - point_type = 'ont'
    
    Args:
        create_missing: Jika False, fungsi hanya menghitung tanpa create record
    
    Return:
        Tuple (created_count, skipped_count)
    
    Note:
        Record baru akan otomatis memicu signal provisioning sehingga
        data teknis akan diambil dari GenieACS selanjutnya.
    """
    from ..models import InternetPoint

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
                ssid=data.get('ssid') or '',
            )
            logger.info(f"Auto-create InternetPoint untuk device {did}")
        created += 1
    return (created, skipped)


def sync_all_tr069_points(create_missing=False):
    """
    Sync semua InternetPoint yang monitoring_method == 'tr069'.
    
    Lebih efisien dari sync_device_status() karena hanya 1x query ke GenieACS
    untuk semua device, kemudian lookup ke database.
    
    Args:
        create_missing: Jika True, panggil import_tr069_devices() terlebih dahulu
                       untuk add device baru yang muncul di GenieACS
    
    Return:
        Dict {'success': int, 'failed': int, 'skipped': int}
    
    Note:
        Fungsi ini tidak mengubah state di GenieACS, hanya membaca data
        dan update database Django.
    """
    from ..models import InternetPoint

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
