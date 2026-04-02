from django.http import HttpResponse
from django.utils import timezone
from django.contrib import messages
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth.decorators import login_required

from apps.helper.datatable import DataTableRegistry
from apps.helper.decorators import *

from .forms import AssignmentForm, AttachmentForm, AssignmentProgressForm
from .models import Assignment, AssignmentProgress

context = {
    'name': 'Penugasan',
    'create_url': 'create_assignment',
    'list_url'  : 'assignment_list',
    'detail_url'  : 'assignment_detail',
    'update_url'  : 'assignment_update',
    'remove_url'  : 'assignment_remove',
    'progress_url': 'assignment_progress',
    'create_progress_url': 'create_progress',
    
}

@groups_required('Admin Role')
def create_assignment(request):
    create_context = context.copy()
    if request.method == 'POST':
        form = AssignmentForm(request.POST, request.FILES)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.save()
            assignment.technicians.set([assignment.technician])

            return redirect('assignment_list')  # arahkan ke daftar pengaduan
    else:
        form = AssignmentForm()
    create_context.update({
        'form': form,
        'page_title': 'Tambah',
    })
    
    return render(request, 'assignment/assignment_form.html', create_context)

@groups_required('Technician Role', 'Admin Role', 'Supervisor Role')
@permissions_required('assignment.view_assignment')
def assignment_list(request):
    dt_cls = DataTableRegistry.get('assignment')
    if dt_cls:
        dt = dt_cls()
        return dt.render(request)
    return HttpResponse('> DataTableRegistry Not Found')

@groups_required('Technician Role', 'Admin Role', 'Supervisor Role')
@permissions_required('assignment.view_assignment')
@load_object(Assignment)
@own_or_groups('technicians', ['Admin Role', 'Supervisor Role'])
def assignment_detail(request, id):
    assignment = request.obj
    form = AttachmentForm()
    detail_context = context.copy()
    detail_context.update({
        'obj': assignment,
        'form': form
    })
    return render(request, "assignment/assignment_detail.html", detail_context)

@groups_required('Admin Role')
@load_object(Assignment)
def assignment_update(request, id):
    assignment = request.obj
    update_context = context.copy()
    
    if request.method == "POST":
        form = AssignmentForm(request.POST, request.FILES, instance=assignment)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.save()
            assignment.technicians.set([assignment.technician])

            return redirect('assignment_list')
    else:
        form = AssignmentForm(instance=assignment)
    update_context.update({
        'form': form,
        'page_title': 'Ubah',
    })

    return render(request, 'assignment/assignment_form.html', update_context)

@groups_required('Admin Role')
@load_object(Assignment)
@own_or_groups('technicians', ['Admin Role'])
def assignment_remove(request, id):
    assignment = request.obj
    assignment.delete()
    return redirect("assignment_list")

@groups_required('Admin Role', 'Technician Role')
@load_object(Assignment)
@own_or_groups('technicians', ['Admin Role'])
def technician_approve(request, id):
    if request.method == 'POST':
        form = AttachmentForm(request.POST, request.FILES)
        assignment = request.obj
        if form.is_valid():
            assignment.technician_approved = True
            assignment.status = 'success'

            file = form.cleaned_data.get('attachment')

            if file:
                assignment.attachment = file

            if assignment.finish_at is None:
                assignment.finish_at = timezone.now()

            AssignmentProgress.objects.create(
                assignment=assignment,
                title='Pengaduan Selesai',
                note='Pengaduan berhasil diselesaikan oleh pihak penanggung jawab.',
            )

            assignment.save()

            return redirect('assignment_detail', id=id)
        
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(request, f"{field}: {error}")

        return redirect('assignment_detail', id=id)
    
    return redirect('dashboard')

@groups_required('Admin Role', 'Technician Role', 'Supervisor Role')
@load_object(Assignment)
@own_or_groups('technicians', ['Admin Role', 'Supervisor Role'])
def create_tracker(request, id):
    if request.method == 'POST':
        form = AssignmentProgressForm(request.POST)
        if form.is_valid():
            assignmentProgress = form.save(commit=False)
            assignmentProgress.assignment = request.obj
            assignmentProgress.save()
            return redirect('assignment_detail', assignmentProgress.assignment.id)  # arahkan ke assignment
    else:
        form = AssignmentProgressForm()
        create_context = context.copy()
        create_context.update({
            'form': form,
            'id': id, 
            'page_title': 'Tambah Progress',
        })
    
    return render(request, 'assignment/assignment_progress_form.html', create_context)

@groups_required('Admin Role', 'Technician Role', 'Supervisor Role')
@load_object(Assignment)
@own_or_groups('technicians', ['Admin Role', 'Supervisor Role'])
def view_tracker(request, id):
    assignment = request.obj
    progress_logs = assignment.progress_logs.order_by('-created_at')
    tracker_context = context.copy()
    tracker_context.update({
        'logs': progress_logs, 
        'page_title': 'Progress',
        'id': id,
    })
    return render(request, 'assignment/assignment_progress.html', tracker_context)
    