from datetime import datetime, timedelta
from django.utils import timezone
from django.contrib import messages
from django.shortcuts import get_object_or_404, render, redirect
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Avg, F, ExpressionWrapper, DurationField, Q
from django.db.models.functions import TruncMonth, TruncDate
from django.http import JsonResponse, HttpResponse
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
import json
from pywebpush import WebPushException
from webpush.utils import send_to_subscription

from apps.helper.helper import date_format_id, create_letter_number
from apps.helper.assignment import assign_task
from apps.assignment.models import Assignment
from django.contrib.auth import get_user_model
from apps.helper.decorators import *

from .forms import ComplaintForm, UnverifiedComplaintPublicForm
from .models import Complaint, UnverifiedComplaint
from .documents import (
    download_news,
    download_assignment_letter,
    download_official_memo,
    download_document,
)
from apps.helper.datatable import DataTableRegistry

User = get_user_model()
context = {
    'name': 'Pengaduan',
    'create_url': 'create_complaint',
    'list_url'  : 'complaint_list',
    'detail_url'  : 'complaint_detail',
    'update_url'  : 'complaint_update',
    'remove_url'  : 'complaint_remove',
}

PUBLIC_SUBMIT_RATE_LIMIT_MAX = 5
PUBLIC_SUBMIT_RATE_LIMIT_WINDOW_SECONDS = 15 * 60


def _redirect_back_or_dashboard(request):
    referer = request.META.get('HTTP_REFERER', '')
    if referer and url_has_allowed_host_and_scheme(
        url=referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(referer)
    return redirect('dashboard')


def _get_client_ip(request):
    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded_for:
        return forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def _public_submit_rate_limit_key(ip_address):
    return f"public-complaint-submit:{ip_address or 'unknown'}"


def _is_public_submit_rate_limited(ip_address):
    key = _public_submit_rate_limit_key(ip_address)
    count = cache.get(key, 0)
    return count >= PUBLIC_SUBMIT_RATE_LIMIT_MAX


def _increase_public_submit_counter(ip_address):
    key = _public_submit_rate_limit_key(ip_address)
    current = cache.get(key)
    if current is None:
        cache.set(key, 1, timeout=PUBLIC_SUBMIT_RATE_LIMIT_WINDOW_SECONDS)
        return

    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, current + 1, timeout=PUBLIC_SUBMIT_RATE_LIMIT_WINDOW_SECONDS)


def public_complaint_create(request):
    client_ip = _get_client_ip(request)

    if request.method == 'POST':
        if _is_public_submit_rate_limited(client_ip):
            messages.error(request, 'Terlalu banyak percobaan kirim pengaduan dari IP ini. Coba lagi 15 menit lagi.')
            form = UnverifiedComplaintPublicForm(request.POST, request.FILES)
            return render(request, 'complaint/public_complaint_form.html', {'form': form})

        _increase_public_submit_counter(client_ip)

        form = UnverifiedComplaintPublicForm(request.POST, request.FILES)
        if form.is_valid():
            unverified = form.save(commit=False)
            unverified.submitted_ip = client_ip
            unverified.submitted_user_agent = request.META.get('HTTP_USER_AGENT', '')[:255]
            unverified.save()
            return redirect('public_complaint_success', ticket_code=unverified.ticket_code)
    else:
        form = UnverifiedComplaintPublicForm()

    return render(request, 'complaint/public_complaint_form.html', {'form': form})


def public_complaint_success(request, ticket_code):
    complaint = get_object_or_404(UnverifiedComplaint, ticket_code=ticket_code)
    return render(
        request,
        'complaint/public_complaint_success.html',
        {'ticket_code': complaint.ticket_code, 'obj': complaint},
    )


def public_complaint_status(request):
    status_descriptions = {
        UnverifiedComplaint.STATUS_SUBMITTED: 'Pengaduan sudah masuk ke sistem dan sedang menunggu verifikasi petugas.',
        UnverifiedComplaint.STATUS_VERIFIED: 'Pengaduan sudah diverifikasi dan siap dikonversi menjadi penugasan resmi.',
        UnverifiedComplaint.STATUS_REJECTED: 'Pengaduan ditolak karena data tidak valid atau tidak memenuhi syarat penanganan.',
        UnverifiedComplaint.STATUS_CONVERTED: 'Pengaduan sudah dikonversi menjadi complaint resmi dan sedang/akan ditangani teknisi.',
    }

    ticket_code = (request.GET.get('ticket_code') or '').strip().upper()
    searched = bool(ticket_code)
    obj = None
    status_description = ''

    if searched:
        obj = UnverifiedComplaint.objects.filter(ticket_code__iexact=ticket_code).select_related('converted_complaint').first()
        if obj:
            status_description = status_descriptions.get(obj.status, '-')

    return render(
        request,
        'complaint/public_complaint_status.html',
        {
            'ticket_code': ticket_code,
            'searched': searched,
            'obj': obj,
            'status_description': status_description,
        },
    )


@groups_required('Admin Role', 'Supervisor Role', 'Technician Role')
def unverified_complaint_list(request):
    status_filter = request.GET.get('status', '')
    q = (request.GET.get('q') or '').strip()

    qs = UnverifiedComplaint.objects.all().order_by('-created_at')

    if status_filter:
        qs = qs.filter(status=status_filter)

    if q:
        qs = qs.filter(
            Q(ticket_code__icontains=q)
            | Q(complainant_name__icontains=q)
            | Q(location__icontains=q)
            | Q(title__icontains=q)
        )

    paginator = Paginator(qs, 15)
    page_number = request.GET.get('page')
    items = paginator.get_page(page_number)

    return render(
        request,
        'complaint/unverified_complaint_list.html',
        {
            'items': items,
            'status_filter': status_filter,
            'q': q,
            'status_choices': UnverifiedComplaint.STATUS_LIST,
        },
    )


@groups_required('Admin Role', 'Supervisor Role', 'Technician Role')
@load_object(UnverifiedComplaint)
def unverified_complaint_detail(request, id):
    technicians = User.objects.filter(groups__name='Technician Role').distinct().order_by('first_name', 'username')
    reporter_users = User.objects.filter(groups__name='User Role').distinct().order_by('first_name', 'username')
    return render(
        request,
        'complaint/unverified_complaint_detail.html',
        {
            'obj': request.obj,
            'technicians': technicians,
            'reporter_users': reporter_users,
        }
    )


@groups_required('Admin Role', 'Supervisor Role', 'Technician Role')
@load_object(UnverifiedComplaint)
def unverified_complaint_verify(request, id):
    if request.method != 'POST':
        return redirect('unverified_complaint_detail', id=id)

    note = (request.POST.get('verification_note') or '').strip()

    try:
        request.obj.verify(verified_by=request.user, note=note)
        messages.success(request, 'Pengaduan berhasil diverifikasi.')
    except ValidationError as exc:
        messages.error(request, '; '.join(exc.messages))

    return redirect('unverified_complaint_detail', id=id)


@groups_required('Admin Role', 'Technician Role')
@load_object(UnverifiedComplaint)
def unverified_complaint_reject(request, id):
    if request.method != 'POST':
        return redirect('unverified_complaint_detail', id=id)

    reason = (request.POST.get('rejection_reason') or '').strip()
    note = (request.POST.get('verification_note') or '').strip()

    try:
        request.obj.reject(rejected_by=request.user, reason=reason, note=note)
        messages.success(request, 'Pengaduan berhasil ditolak.')
    except ValidationError as exc:
        messages.error(request, '; '.join(exc.messages))

    return redirect('unverified_complaint_detail', id=id)


@groups_required('Admin Role', 'Technician Role')
@load_object(UnverifiedComplaint)
def unverified_complaint_convert(request, id):
    if request.method != 'POST':
        return redirect('unverified_complaint_detail', id=id)

    obj = request.obj

    if obj.status != UnverifiedComplaint.STATUS_VERIFIED:
        messages.error(request, 'Hanya pengaduan berstatus verified yang bisa dikonversi.')
        return redirect('unverified_complaint_detail', id=id)

    # Resolve the user account linked to the public complainant
    complaint_user_id = request.POST.get('complaint_user')
    if not complaint_user_id:
        messages.error(request, 'User pelapor wajib dipilih.')
        return redirect('unverified_complaint_detail', id=id)
    complaint_user = User.objects.filter(id=complaint_user_id, groups__name='User Role').first()
    if complaint_user is None:
        messages.error(request, 'User pelapor tidak valid.')
        return redirect('unverified_complaint_detail', id=id)

    is_admin = request.user.groups.filter(name='Admin Role').exists()
    is_technician = request.user.groups.filter(name='Technician Role').exists()

    if is_admin:
        technician_id = request.POST.get('technician')
        team_ids = request.POST.getlist('technicians')

        if not technician_id:
            messages.error(request, 'Teknisi penanggung jawab wajib dipilih.')
            return redirect('unverified_complaint_detail', id=id)

        technician = User.objects.filter(id=technician_id, groups__name='Technician Role').first()
        if technician is None:
            messages.error(request, 'Teknisi penanggung jawab tidak valid.')
            return redirect('unverified_complaint_detail', id=id)

        if not team_ids:
            messages.error(request, 'Minimal pilih 1 teknisi yang menangani.')
            return redirect('unverified_complaint_detail', id=id)

        team_ids = [str(tid) for tid in team_ids]
        if str(technician.id) not in team_ids:
            team_ids.append(str(technician.id))

        team_users = list(User.objects.filter(id__in=team_ids, groups__name='Technician Role').distinct())
        if not team_users:
            messages.error(request, 'Daftar teknisi yang menangani tidak valid.')
            return redirect('unverified_complaint_detail', id=id)
    elif is_technician:
        technician = request.user
        team_users = [request.user]
    else:
        messages.error(request, 'Anda tidak memiliki akses untuk melakukan konversi.')
        return redirect('unverified_complaint_detail', id=id)

    default_description = f"Pengaduan tipe: {obj.get_complaint_type_display()}"

    try:
        with transaction.atomic():
            complaint = Complaint.objects.create(
                user=complaint_user,
                title=obj.title,
                description=(obj.description or '').strip() or default_description,
                location=obj.location,
                complainant=obj.complainant_name,
                attachment=obj.attachment,
                complaint_type=obj.complaint_type,
                hardware_type=obj.hardware_type,
                hardware_status=obj.hardware_status,
                natural_conditions=obj.natural_conditions or '-',
            )

            assignment = Assignment.objects.create(
                source_type='complaint',
                complaint=complaint,
                technician=technician,
            )
            assignment.technicians.set(team_users)

            obj.mark_converted(complaint)

        messages.success(request, 'Pengaduan berhasil dikonversi dan ditugaskan ke teknisi.')
        return redirect('complaint_detail', id=complaint.id)
    except ValidationError as exc:
        messages.error(request, '; '.join(exc.messages))
    except Exception:
        messages.error(request, 'Terjadi kesalahan saat konversi pengaduan.')

    return redirect('unverified_complaint_detail', id=id)

@login_required
def create_complaint(request):
    if request.method == 'POST':
        form = ComplaintForm(request.POST, request.FILES)
        if form.is_valid():
            technician_id = assign_task()
            technician = User.objects.filter(id=technician_id).first() if technician_id else None

            if technician is None:
                form.add_error(None, 'Belum ada petugas yang bisa di-assign.')
            else:
                complaint = form.save(commit=False)
                complaint.user = request.user
                complaint.save()

                assignment = Assignment.objects.create(
                    source_type='complaint',
                    complaint=complaint,
                    technician=technician,
                )
                assignment.technicians.add(technician)

                return redirect('complaint_list')  # arahkan ke daftar pengaduan
    else:
        form = ComplaintForm()

    create_context = context.copy()
    create_context.update({
        'form': form,
        'page_title': 'Tambah',
    })
    
    return render(request, 'complaint/complaint_form.html', create_context)

@login_required
@permissions_required('complaint.view_complaint')
def complaint_list(request):
    dt_cls = DataTableRegistry.get('complaint')
    if dt_cls:
        dt = dt_cls()
        return dt.render(request)
    return HttpResponse('> DataTableRegistry Not Found')


@login_required
@load_object(Complaint)
@own_or_groups('user', ['Technician Role', 'Admin Role', 'Supervisor Role'])
def complaint_detail(request, id):
    complaint = request.obj
    detail_context = context.copy()
    detail_context.update({
        'obj': complaint,
    })
    return render(request, 'complaint/complaint_detail.html', detail_context)

@groups_required('User Role', 'Admin Role')
@load_object(Complaint)
@own_or_groups('user', ['User Role', 'Admin Role'])
def complaint_update(request, id):
    complaint = request.obj
    
    if request.method == "POST":
        form = ComplaintForm(request.POST, request.FILES, instance=complaint)
        if form.is_valid():
            form.save()
            return redirect('complaint_list')
    else:
        form = ComplaintForm(instance=complaint)
        update_context = context.copy()
        update_context.update({
            'form': form, 
            'page_title': 'Ubah',
        })

    return render(request, 'complaint/complaint_form.html', update_context)
    

@groups_required('User Role', 'Admin Role')
@load_object(Complaint)
@own_or_groups('user', ['User Role', 'Admin Role'])
def complaint_remove(request, id):
    complaint = request.obj
    complaint.delete()
    return redirect("complaint_list")

@groups_required('User Role')
@load_object(Complaint)
@own_or_groups('user', ['User Role'])
def user_approve(request, id):
    if request.method == 'POST':
        complaint = request.obj
        complaint.status = 'success'
        assignment = complaint.assignment
        assignment.user_approved = True

        if assignment.finish_at is None:
            assignment.finish_at = timezone.now()

        complaint.save()
        assignment.save()

        return redirect('complaint_detail', id=id)
    return redirect('dashboard')


def _can_use_internal_push(user):
    if user.is_superuser:
        return True
    return user.groups.filter(name__in=['Admin Role', 'Supervisor Role', 'Technician Role']).exists()


def _send_payload_to_user_subscriptions(user, payload, ttl=1000):
    payload_text = json.dumps(payload)
    delivered = 0
    expired = 0
    failed = 0
    last_error = ''

    push_infos = user.webpush_info.select_related('subscription').all()
    for push_info in push_infos:
        subscription = push_info.subscription
        subscription_id = subscription.id

        try:
            send_to_subscription(subscription, payload_text, ttl=ttl)
            # django-webpush will delete expired subscriptions (HTTP 410).
            if subscription.__class__.objects.filter(id=subscription_id).exists():
                delivered += 1
            else:
                expired += 1
        except WebPushException as exc:
            failed += 1
            last_error = str(exc)

    return {
        'delivered': delivered,
        'expired': expired,
        'failed': failed,
        'last_error': last_error,
        'total': push_infos.count(),
    }


@login_required
def webpush_send_test(request):
    if request.method != 'POST':
        return redirect('dashboard')

    if not _can_use_internal_push(request.user):
        raise PermissionDenied

    if not getattr(settings, 'WEBPUSH_ENABLED', False):
        messages.error(request, 'Web Push belum aktif. Isi VAPID key di konfigurasi terlebih dahulu.')
        return _redirect_back_or_dashboard(request)

    if request.user.webpush_info.count() == 0:
        messages.warning(request, 'Browser ini belum subscribe notifikasi. Klik tombol Subscribe dulu.')
        return _redirect_back_or_dashboard(request)

    payload = {
        'head': 'Test Push NOC Kominfo',
        'body': 'Notifikasi uji berhasil dipicu dari dashboard.',
        'icon': request.build_absolute_uri('/static/img/logo-dumai-head.png'),
        'url': request.build_absolute_uri(reverse('dashboard')),
    }

    try:
        result = _send_payload_to_user_subscriptions(request.user, payload, ttl=1000)

        if result['delivered'] > 0:
            message = f"Push test terkirim ke {result['delivered']} subscription."
            if result['expired'] > 0:
                message += f" {result['expired']} subscription expired dan dibersihkan."
            messages.success(request, message)
        elif result['expired'] > 0 and result['failed'] == 0:
            messages.warning(
                request,
                'Semua subscription expired. Klik Unsubscribe lalu Subscribe lagi di browser ini.',
            )
        elif result['failed'] > 0:
            detail = f" Detail: {result['last_error']}" if result['last_error'] else ''
            messages.error(request, f"Gagal kirim ke {result['failed']} subscription.{detail}")
        else:
            messages.warning(request, 'Tidak ada subscription aktif yang bisa dikirimi push.')
    except Exception:
        messages.error(request, 'Terjadi kesalahan saat mengirim push test.')

    return _redirect_back_or_dashboard(request)

@login_required
@permissions_required('complaint.can_view_statistic')
def index_statistics(request):
    # ─── Ambil Parameter Filter ──────────────────────────────
    status_filter = request.GET.get('status', 'semua')
    range_filter  = request.GET.get('range', 'semua')       # dalam hari
    tgl_awal      = request.GET.get('tgl_awal', '')
    tgl_akhir     = request.GET.get('tgl_akhir', '')

    # ─── Base Queryset ────────────────────────────────────────
    qs = Complaint.objects.all()

    # ─── Filter Tanggal ───────────────────────────────────────
    today = timezone.now()

    if tgl_awal and tgl_akhir:
        # Custom range dari date picker
        try:
            dt_awal  = datetime.strptime(tgl_awal, '%Y-%m-%d')
            dt_akhir = datetime.strptime(tgl_akhir, '%Y-%m-%d') + timedelta(days=1)
            qs = qs.filter(created_at__range=[dt_awal, dt_akhir])
            range_label = f"{tgl_awal} s/d {tgl_akhir}"
        except ValueError:
            range_label = "Semua Waktu"
    elif range_filter != 'semua':
        try:
            days = int(range_filter)
            since = today - timedelta(days=days)
            qs = qs.filter(created_at__gte=since)
            range_label = f"{days} Hari Terakhir"
        except ValueError:
            range_label = "Semua Waktu"
    else:
        range_label = "Semua Waktu"

    # ─── Filter Status ────────────────────────────────────────
    # Sesuaikan nilai status dengan model Anda
    # Contoh: 'pending', 'diproses', 'selesai', 'ditolak'
    STATUS_CHOICES = {
        'waiting'  : 'Diproses',
        'success' : 'Selesai',
    }

    if status_filter != 'semua':
        qs = qs.filter(status=status_filter)

    # ─── Summary Cards ────────────────────────────────────────
    total        = qs.count()
    total_selesai  = qs.filter(status='success').count()
    total_diproses = qs.filter(status='waiting').count()

    # Persentase penyelesaian
    pct_selesai = round((total_selesai / total * 100), 1) if total > 0 else 0
    pct_diproses = 100.00 - pct_selesai

    # Rata-rata waktu penyelesaian (hari) — hanya untuk yang sudah selesai
    # Pastikan model Anda punya field updated_at atau selesai_at
    try:
        avg_duration = qs.filter(
            status='success',
            updated_at__isnull=False
        ).annotate(
            durasi=ExpressionWrapper(
                F('updated_at') - F('created_at'),
                output_field=DurationField()
            )
        ).aggregate(rata=Avg('durasi'))['rata']

        avg_hari = round(avg_duration.days, 1) if avg_duration else 0
    except Exception:
        avg_hari = 0

    # ─── Data Grafik 1: Tren Per Bulan ───────────────────────
    tren_data = (
        qs.annotate(bulan=TruncMonth('created_at'))
          .values('bulan')
          .annotate(jumlah=Count('id'))
          .order_by('bulan')
    )
    tren_labels  = [item['bulan'].strftime('%b %Y') for item in tren_data if item['bulan']]
    tren_values  = [item['jumlah'] for item in tren_data if item['bulan']]

    # ─── Data Grafik 2: Distribusi Status ────────────────────
    status_data   = qs.values('status').annotate(jumlah=Count('id')).order_by('-jumlah')
    status_labels = [STATUS_CHOICES.get(item['status'], item['status']) for item in status_data]
    status_values = [item['jumlah'] for item in status_data]

    # Warna untuk tiap status
    STATUS_COLORS = {
        'waiting'  : '#FFC107',
        'success'  : '#198754',
    }
    status_colors = [STATUS_COLORS.get(item['status'], '#6c757d') for item in status_data]

    # ─── Data Grafik 3: Pengaduan Per Hari (7 hari terakhir) ─
    last_7 = today - timedelta(days=6)
    harian_data = (
        qs.filter(created_at__gte=last_7)
          .annotate(hari=TruncDate('created_at'))
          .values('hari')
          .annotate(jumlah=Count('id'))
          .order_by('hari')
    )
    # Lengkapi hari yang kosong
    harian_map = {item['hari']: item['jumlah'] for item in harian_data if item['hari']}
    harian_labels = []
    harian_values = []
    for i in range(7):
        tgl = (today - timedelta(days=6-i)).date()
        harian_labels.append(tgl.strftime('%d %b'))
        harian_values.append(harian_map.get(tgl, 0))

    # ─── Tabel 5 Pengaduan Terbaru ────────────────────────────
    pengaduan_terbaru = qs.order_by('-created_at')[:5]

    # ─── Context ──────────────────────────────────────────────
    statistic_context = context.copy()
    statistic_context.update({
        # Summary
        'total'          : total,
        'total_selesai'  : total_selesai,
        'total_diproses' : total_diproses,
        'pct_selesai'    : pct_selesai,
        'pct_diproses'   : pct_diproses,
        'avg_hari'       : avg_hari,

        # Grafik (JSON untuk ApexCharts)
        'tren_labels'    : json.dumps(tren_labels),
        'tren_values'    : json.dumps(tren_values),
        'status_labels'  : json.dumps(status_labels),
        'status_values'  : json.dumps(status_values),
        'status_colors'  : json.dumps(status_colors),
        'harian_labels'  : json.dumps(harian_labels),
        'harian_values'  : json.dumps(harian_values),

        # Tabel
        'pengaduan_terbaru' : pengaduan_terbaru,

        # Filter aktif (untuk mengisi ulang form)
        'status_filter'  : status_filter,
        'range_filter'   : range_filter,
        'tgl_awal'       : tgl_awal,
        'tgl_akhir'      : tgl_akhir,
        'range_label'    : range_label,
        'status_choices' : STATUS_CHOICES,
    })

    return render(request, 'complaint/complaint_statistic.html', statistic_context)