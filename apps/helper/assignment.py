from django.contrib.auth import get_user_model
from django.db.models import Count, Q

def fetch_users_from_db():
    User = get_user_model()

    return list(
        User.objects.filter(groups__name="Technician Role")
        .annotate(
            workload=Count(
                "assigned_tasks",
                filter=Q(assigned_tasks__status="waiting")
            )
        )
        .values("id", "workload")
    )

def assign_task():
    users = fetch_users_from_db()
    if not users:
        return None

    # Hanya teknisi yang dipilih, berdasarkan workload paling kecil.
    return min(users, key=lambda u: u["workload"])["id"]
