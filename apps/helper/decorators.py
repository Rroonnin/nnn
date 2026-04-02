from functools import wraps
from django.conf import settings
from django.shortcuts import get_object_or_404, redirect, render
from django.core.exceptions import PermissionDenied

def groups_required(*group_names):
    def decorator(view_func):
        def _wrapped_view(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return redirect(settings.LOGIN_URL)

            if not user.groups.filter(name__in=group_names).exists():
                raise PermissionDenied

            return view_func(request, *args, **kwargs)

        return _wrapped_view
    return decorator


def permissions_required(*perm_names):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return redirect(settings.LOGIN_URL)

            if not user.has_perms(perm_names):
                raise PermissionDenied

            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator

def load_object(model, param="id", attr="obj"):
    """
    Load object berdasarkan param (misal pk/id) dari URL.
    Simpan di request.<attr>.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not hasattr(request, attr):
                pk = kwargs.get(param)
                setattr(request, attr, get_object_or_404(model, pk=pk))
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator

def own_or_groups(owner_field, allowed_groups=None, attr="obj", redirect_to=None):
    if allowed_groups is None:
        allowed_groups = []

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            user = request.user

            if not user.is_authenticated:
                return redirect("login")

            # Ambil object yang sudah di-load sebelumnya
            obj = getattr(request, attr, None)

            if obj is None:
                raise Exception(f"Object '{attr}' belum diload. Pastikan decorator load_object dipanggil sebelum own_or_groups.")

            # Jika user dalam allowed groups → bypass
            if user.groups.filter(name__in=allowed_groups).exists():
                return view_func(request, *args, **kwargs)

            # Cek kepemilikan untuk FK atau relasi many-to-many.
            owner_attr = getattr(obj, owner_field)
            if hasattr(owner_attr, 'filter'):
                is_owner = owner_attr.filter(pk=user.pk).exists()
            else:
                is_owner = owner_attr == user

            if not is_owner:
                if redirect_to == None:
                    raise PermissionDenied
                else:
                    return redirect(redirect_to)
                # atau:
                # raise PermissionDenied()

            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
