from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.pages.models import InternetPoint
from apps.pages.services import fetch_and_sync_virtual_fields, update_ont_wifi_credentials
from apps.helper.decorators import groups_required


@groups_required('Admin Role', 'Supervisor Role', 'Technician Role')
def index(request):
    internet_points = InternetPoint.objects.all().order_by("name")
    context = {
        "internet_points": internet_points,
    }
    return render(request, "gacs/index.html", context)


@groups_required('Admin Role', 'Supervisor Role', 'Technician Role')
def manage_device(request, pk):
    point = get_object_or_404(InternetPoint, pk=pk)
    active_tab = request.GET.get("tab", "info")

    if request.method == "POST":
        action = (request.POST.get("action") or "update_wifi").strip()

        if action == "fetch_virtual_data":
            active_tab = "info"
            wlan_index = (request.POST.get("wlan_index") or "1").strip()
            ok, data = fetch_and_sync_virtual_fields(point, wlan_index=wlan_index)

            if ok:
                messages.success(request, data.get("message") or "Fetch data device berhasil.")
            else:
                messages.error(request, data.get("error") or "Fetch data device gagal.")
                if data.get("updated_fields"):
                    messages.info(request, "Fetch tetap dijalankan untuk path yang tersedia.")
        else:
            active_tab = "manage"
            ssid = (request.POST.get("ssid") or "").strip()
            password = (request.POST.get("password") or "").strip()
            confirm_password = (request.POST.get("confirm_password") or "").strip()
            wlan_index = (request.POST.get("wlan_index") or "1").strip()

            if point.monitoring_method != "tr069":
                messages.error(request, "Device ini tidak memakai monitoring TR-069.")
            elif not ssid and not password:
                messages.error(request, "Isi minimal SSID atau Password.")
            elif password and password != confirm_password:
                messages.error(request, "Password dan konfirmasi password tidak sama.")
            else:
                ok, data = update_ont_wifi_credentials(
                    internet_point=point,
                    ssid=ssid or None,
                    password=password or None,
                    wlan_index=wlan_index,
                )
                if ok:
                    messages.success(request, "Perintah update SSID/Password berhasil dikirim ke GenieACS.")
                else:
                    messages.error(request, data.get("error") or "Gagal mengirim perintah ke GenieACS.")

        base_url = reverse("gacs-manage-device", kwargs={"pk": point.pk})
        return redirect(f"{base_url}?tab={active_tab}")

    context = {
        "point": point,
        "active_tab": active_tab,
    }
    return render(request, "gacs/manage_device.html", context)
