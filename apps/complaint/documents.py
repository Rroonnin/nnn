from datetime import datetime
import os
import subprocess
import tempfile
import uuid

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect
from docxtpl import DocxTemplate

from apps.helper.helper import date_format_id, create_letter_number
from apps.helper.decorators import groups_required, load_object, own_or_groups

from .models import Complaint


# ─── PDF conversion ──────────────────────────────────────────────────────────

def _generate_download_filename(base_name, extension, complaint_id):
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    random_suffix = uuid.uuid4().hex[:6]
    return f'{base_name}_{complaint_id}_{timestamp}_{random_suffix}.{extension}'

def _docx_to_pdf_response(doc, output_filename):
    """Save a rendered DocxTemplate to a temp file, convert via LibreOffice,
    and return the PDF as an HttpResponse attachment."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        docx_path = os.path.join(tmp_dir, 'document.docx')
        doc.save(docx_path)
        subprocess.run(
            [
                'libreoffice', '--headless',
                '--convert-to', 'pdf',
                '--outdir', tmp_dir,
                docx_path,
            ],
            check=True,
            timeout=30,
        )
        pdf_path = os.path.join(tmp_dir, 'document.pdf')
        with open(pdf_path, 'rb') as f:
            pdf_content = f.read()
    response = HttpResponse(pdf_content, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{output_filename}"'
    return response


# ─── Per-document builders (edit context tiap dokumen di sini) ───────────────

def _build_personal_context(queryset):

    context = {
        'items': [
            {
                'n': i + 1,
                'name': p.get_full_name() or p.username,
                'nip': getattr(getattr(p, 'profile', None), 'nip', ''),
                'grade': getattr(getattr(p, 'profile', None), 'grade', ''),
                'title': (
                    p.profile.get_title_display()
                    if getattr(p, 'profile', None) and getattr(p.profile, 'title', None)
                    else ''
                ),
            }
            for i, p in enumerate(queryset)
        ]
    }
    return context

def _build_news_doc(complaint):
    now = datetime.now()
    datenow = date_format_id(now)
    template_path = os.path.join(
        settings.BASE_DIR, 'static', 'docx',
        'Templat Berita Acara Pengaduan Jaringan.docx'
    )
    doc = DocxTemplate(template_path)
    doc.render({
        'letter_date': datenow,
        'letter_number': create_letter_number(2, now.month, now.year),
        'technician_name': complaint.assignment.get_technician_names(),
        'technician_title': 'Teknisi',
        'organization_name': complaint.user.get_full_name(),
        'organization_address': complaint.user.profile.address,
        'organization_phonenumber': complaint.user.profile.phonenumber,
        'complaint_date': date_format_id(complaint.created_at),
        'complaint_type': complaint.get_complaint_type_display(),
        'complainant': complaint.complainant,
    })
    return doc


def _build_assignment_letter_doc(complaint):
    now = datetime.now()
    datenow = date_format_id(now)
    assignment = getattr(complaint, 'assignment', None)
    queryset = assignment.technicians.all() if assignment else []
    template_path = os.path.join(
        settings.BASE_DIR, 'static', 'docx',
        'Templat Surat Tugas Pengaduan Jaringan.docx'
    )
    doc = DocxTemplate(template_path)
    doc.render({
        'letter_year': now.year,
        'letter_date': datenow,
        'activity_location': complaint.user.get_full_name(),
        'items': _build_personal_context(queryset)['items'],
    })
    return doc


def _build_official_memo_doc(complaint, activity_date=''):
    now = datetime.now()
    datenow = date_format_id(now)
    assignment = getattr(complaint, 'assignment', None)
    queryset = assignment.technicians.all() if assignment else []
    template_path = os.path.join(
        settings.BASE_DIR, 'static', 'docx',
        'Templat Nota Dinas Pengaduan Jaringan.docx'
    )
    doc = DocxTemplate(template_path)
    doc.render({
        'letter_date': datenow,
        'activity_location': complaint.user.get_full_name(),
        'activity_date': activity_date,
        'items': _build_personal_context(queryset)['items'],
    })
    return doc


# ─── Views ───────────────────────────────────────────────────────────────────

_WORD_CONTENT_TYPE = (
    'application/vnd.openxmlformats-officedocument.'
    'wordprocessingml.document'
)


@groups_required('User Role', 'Admin Role')
@load_object(Complaint)
@own_or_groups('user', ['User Role', 'Admin Role'])
def download_news(request, id):
    doc = _build_news_doc(request.obj)
    response = HttpResponse(content_type=_WORD_CONTENT_TYPE)
    filename = _generate_download_filename('Berita_Acara', 'docx', request.obj.id)
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    doc.save(response)
    return response


@groups_required('User Role', 'Admin Role')
@load_object(Complaint)
@own_or_groups('user', ['User Role', 'Admin Role'])
def download_assignment_letter(request, id):
    doc = _build_assignment_letter_doc(request.obj)
    response = HttpResponse(content_type=_WORD_CONTENT_TYPE)
    filename = _generate_download_filename('Surat_Tugas', 'docx', request.obj.id)
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    doc.save(response)
    return response


@groups_required('User Role', 'Admin Role')
@load_object(Complaint)
@own_or_groups('user', ['User Role', 'Admin Role'])
def download_official_memo(request, id):
    activity_date = request.GET.get('activity_date', '')
    doc = _build_official_memo_doc(request.obj, activity_date=activity_date)
    response = HttpResponse(content_type=_WORD_CONTENT_TYPE)
    filename = _generate_download_filename('Nota_Dinas', 'docx', request.obj.id)
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    doc.save(response)
    return response


@groups_required('User Role', 'Admin Role')
@load_object(Complaint)
@own_or_groups('user', ['User Role', 'Admin Role'])
def download_document(request, id):
    if request.method != 'POST':
        return redirect('complaint_detail', id=id)

    document_type = request.POST.get('document_type')
    document_format = request.POST.get('document_format')
    activity_date = request.POST.get('activity_date', '')

    DOCUMENT_CONFIG = {
        'news':              ('Templat Berita Acara Pengaduan Jaringan.docx', 'Berita_Acara'),
        'assignment_letter': ('Templat Surat Tugas Pengaduan Jaringan.docx',                     'Surat_Tugas'),
        'official_memo':     ('Templat Nota Dinas Pengaduan Jaringan.docx',                      'Nota_Dinas'),
    }

    if document_type not in DOCUMENT_CONFIG:
        return redirect('complaint_detail', id=id)

    doc_builders = {
        'news': _build_news_doc,
        'assignment_letter': _build_assignment_letter_doc,
        'official_memo': lambda complaint: _build_official_memo_doc(
            complaint,
            activity_date=activity_date,
        ),
    }

    if document_format == 'word':
        doc = doc_builders[document_type](request.obj)
        response = HttpResponse(content_type=_WORD_CONTENT_TYPE)
        _, base_name = DOCUMENT_CONFIG[document_type]
        filename = _generate_download_filename(base_name, 'docx', request.obj.id)
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        doc.save(response)
        return response

    if document_format == 'pdf':
        _, base_name = DOCUMENT_CONFIG[document_type]
        doc = doc_builders[document_type](request.obj)
        filename = _generate_download_filename(base_name, 'pdf', request.obj.id)
        return _docx_to_pdf_response(doc, filename)

    return redirect('complaint_detail', id=id)
