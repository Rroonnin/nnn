from django.http import HttpResponse
from django.utils import timezone
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth.decorators import login_required

from apps.helper.decorators import *
from apps.helper.datatable import DataTableRegistry

from .forms import BroadcastForm
from .models import Broadcast

context = {
    'name': 'Pemberitahuan',
    'create_url': 'create_broadcast',
    'list_url'  : 'broadcast_list',
    'detail_url'  : 'broadcast_detail',
    'update_url'  : 'broadcast_update',
    'remove_url'  : 'broadcast_remove',
}

@groups_required('Admin Role')
def create_broadcast(request):
    if request.method == 'POST':
        form = BroadcastForm(request.POST, request.FILES)
        if form.is_valid():
            broadcast               = form.save(commit=False)
            broadcast.save()
            return redirect('broadcast_list') 
    else:
        form = BroadcastForm()
        create_context = context.copy()
        create_context.update({
            'form': form, 
            'page_title': 'Tambah',
        })
    
    return render(request, 'broadcast/broadcast_form.html', create_context)

@login_required
@permissions_required('broadcast.view_broadcast')
def broadcast_list(request):
    dt_cls = DataTableRegistry.get('broadcast')
    if dt_cls:
        dt = dt_cls()
        return dt.render(request)
    return HttpResponse('> DataTableRegistry Not Found')

@login_required
@permissions_required('broadcast.view_broadcast')
@load_object(Broadcast)
def broadcast_detail(request, id):
    broadcast = request.obj
    detail_context = context.copy()
    detail_context.update({
        'obj': broadcast,
    })
    return render(request, "broadcast/broadcast_detail.html", detail_context)

@groups_required('Admin Role')
@load_object(Broadcast)
def broadcast_update(request, id):
    broadcast = request.obj
    
    if request.method == "POST":
        form = BroadcastForm(request.POST, request.FILES, instance=broadcast)
        if form.is_valid():
            form.save()
            return redirect('broadcast_list')
    else:
        form = BroadcastForm(instance=broadcast)
        update_context = context.copy()
        update_context.update({
            'form': form, 
            'page_title': 'Ubah',
        })

    return render(request, 'broadcast/broadcast_form.html', update_context)

@groups_required('Admin Role')
@load_object(Broadcast)
def broadcast_remove(request, id):
    broadcast = request.obj
    broadcast.delete()
    return redirect("broadcast_list")
