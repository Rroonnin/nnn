import pdb
from django.conf import settings
from django.shortcuts import render
from django.utils import timezone
from datetime import timedelta
from apps.broadcast.models import Broadcast
from apps.complaint.models import Complaint
from apps.assignment.models import Assignment
from apps.knowledge.models import Article


def public_landing(request):
    # Ambil artikel yang dipublikasikan, limit 6 artikel terbaru
    articles = Article.objects.filter(is_published=True).order_by('-created_at')[:6]
    
    context = {
        'articles': articles,
    }
    return render(request, 'pages/public_landing.html', context)

def index(request):
    # Akun Saya
    user = request.user

    # Pemberitahuan Aktif
    active_broadcasts = []
    for b in Broadcast.objects.filter(status="active"):
        end_at = b.created_at + timedelta(days=b.day_active)
        if end_at > timezone.now():
            # Dipakai untuk badge "X hari lagi" di dashboard.
            b.remaining_days = max(1, (end_at.date() - timezone.now().date()).days)
            active_broadcasts.append(b)

    my_complaints = None
    complaint_waiting_counts = 0
    assignments = None
    assignment_waiting_counts = 0
    complaints = None
    if request.user.groups.filter(name='User Role').exists():
        my_complaints = Complaint.objects.filter(
            user=user
        ).order_by('-created_at')
        complaint_waiting_counts = my_complaints.filter(status='waiting').count
    elif request.user.is_authenticated:
        assignments = Assignment.objects.filter(
            technician=user
        ).order_by('-created_at')
        assignment_waiting_counts = assignments.filter(status='waiting').count

        complaints = Complaint.objects.all().order_by('-created_at')

    # Grafana All Usage
    url = None
    if settings.GRAFANA_ENABLED:
        base_url = settings.GRAFANA_URL.rstrip('/')
        url = base_url + '/d/'
        # add dashboard uid
        url += 'RPHGf7Mvz/'
        # add slug
        url += 'all-bandwidth'
        # add parameter
        url += '?'
        url += 'orgId=1'
        url += '&refresh=10s'
        url += '&kiosk'

    context = {
        'parent': 'dashboard',
        'segment': 'dashboardv1',

        # 
        'broadcasts': active_broadcasts,
        'my_complaints': my_complaints if my_complaints is not None else None,
        'complaint_waiting_counts': complaint_waiting_counts,
        'assignments': assignments if assignments is not None else None,
        'assignment_waiting_counts': assignment_waiting_counts,
        'complaints': complaints if complaints is not None else None,

        # 
        'grafana_src_url': url,
        'grafana_enabled': settings.GRAFANA_ENABLED,

    }
    # pdb.set_trace()
    return render(request, 'pages/index.html', context)
    