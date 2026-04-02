from .services import sync_all_tr069_points


def task_sync_devices(create_missing: bool = True):
    """Periodic task untuk sinkronisasi device.

    Dengan ``create_missing`` bernilai ``True`` (default) fungsi ini akan
    otomatis menambahkan ``InternetPoint`` kosong untuk setiap device TR‑069
    yang ditemukan di GenieACS tetapi belum direkam di database.
    """
    result = sync_all_tr069_points(create_missing=create_missing)
    return result