from datetime import timedelta
from django.utils import timezone
from django.db.models import Max

def is_expired(obj):
    if not obj:
        return False
    return obj.created_at + timedelta(days=obj.day_active) < timezone.now()

def date_format_id(dt):
    bulan_id = [
        "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember"
    ]

    return f"{dt.day} {bulan_id[dt.month - 1]} {dt.year}"

def create_letter_number(serial_number, bulan, tahun):
    bulan_romawi = [
        "I", "II", "III", "IV", "V", "VI",
        "VII", "VIII", "IX", "X", "XI", "XII"
    ]

    # return f"{serial_number:03d}/INFRA/DISKOMINFOTIKSAN/{bulan_romawi[bulan - 1]}/{tahun}"
    return f"500.12.15.1/{serial_number:03d}/DISKOMINFOTIKSAN-INFRA/{tahun}"

def get_serial_number(model, field_name):
    now = timezone.now()

    result = (
        model.objects
        .filter(
            created_at__year=now.year,
        )
        .aggregate(max_number=Max(field_name))
    )

    return (result["max_number"] or 0) + 1
