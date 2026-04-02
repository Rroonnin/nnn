import pdb
from django.shortcuts import render
from apps.helper.decorators import *
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.models import User
from .models import UserProfile
from .forms import ProfileForm

from django.contrib.auth.decorators import login_required

context = {
    'name': 'Profil',
    'detail_url'  : 'userprofile_detail',
    'update_url'  : 'userprofile_update',
}

# Create your views here.
@load_object(User)
@own_or_groups('user', ['Admin Role'])
def userprofile_update(request, id):
    user = request.obj
    profile, created = UserProfile.objects.get_or_create(user=user)

    if profile is not None or created:
        if request.method == 'POST':
            form = ProfileForm(request.POST, request.FILES, instance=profile)
            if form.is_valid():
                form.save()
                return redirect('userprofile_detail', user.id)
        else:
            form = ProfileForm(instance=profile)
            update_context = context.copy()
            update_context.update({
                'form': form,
                'page_title': 'Ubah',
            })
            return render(request, 'profile/profile_update.html', update_context)
    
    return redirect('/')
    

@login_required
@load_object(User)
def userprofile_detail(request, id):
    user = request.obj
    profile, created = UserProfile.objects.get_or_create(user=user)
    if profile is not None or created:
        detail_context = context.copy()
        detail_context.update({
            'obj': user,
            'profile': profile,
        })
        return render(request, 'profile/profile_detail.html', detail_context)
    return redirect('/')