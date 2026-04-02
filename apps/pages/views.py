from django.shortcuts import render
from django.http import HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
from .models import InternetPoint, FiberConnection

# Create your views here.

def index(request):

    # Page from the theme 
    return render(request, 'pages/index.html')


# api untuk query smua titik internet
@login_required(login_url='/accounts/login/')
def internet_points_json(request):
    data = []
    for p in InternetPoint.objects.all():
        data.append({
            "name": p.name,
            "latitude": p.latitude,
            "longitude": p.longitude,
            "provider": p.provider,
            "point_type": p.point_type,
            "point_type_d": p.get_point_type_display(),
            'status': p.status,
            "description": p.description,

            # Monitoring Data
            "status": p.status,
            "monitoring_method": p.monitoring_method,
            "last_seen": p.last_seen.strftime("%d %b %Y %H:%M") if p.last_seen else None,
            "uptime_human": p.uptime_human,
            "software_version": p.software_version,
            "wan_ip": str(p.wan_ip) if p.wan_ip else None,
        })
    return JsonResponse(data, safe=False)

@login_required(login_url='/accounts/login/')
def internet_map(request):
    return render(request, 'internets/index.html')

@login_required(login_url='/accounts/login/')
def gacs_dashboard(request):
    return render(request, 'gacs/index.html')

@login_required(login_url='/accounts/login/')
def internet_point_detail(request, pk):
    p = InternetPoint.objects.get(pk=pk)
    return JsonResponse({
        'id': p.id,
        'name': p.name,
        'latitude': p.latitude,
        'longitude': p.longitude,
        'point_type': p.point_type,
    })

@login_required(login_url='/accounts/login/')
def fiber_connection_json(request):
    connections = FiberConnection.objects.select_related('point_from', 'point_to').all()
    data = [{
        'name': c.name,
        'status': c.status,
        'status_display': c.get_status_display(),
        'vendor': c.vendor,
        'description': c.description,
        'route': c.route,  # list waypoints [[lat,lng], ...]
        'from': {'lat': c.point_from.latitude, 'lng': c.point_from.longitude},
        'from_name': c.point_from.name,
        'from_type': c.point_from.point_type,
        'to': {'lat': c.point_to.latitude, 'lng': c.point_to.longitude},
        'to_name': c.point_to.name,
        'to_type': c.point_to.point_type,
    } for c in connections]
    return JsonResponse(data, safe=False)