from django.conf import settings
from django.http import HttpResponseRedirect


class RedirectAuthenticatedFromLoginMiddleware:
    """Redirect authenticated users when they access login endpoints."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            path = request.path_info.rstrip('/').lower()

            if path in ('/login', '/accounts/login'):
                return HttpResponseRedirect(getattr(settings, 'LOGIN_REDIRECT_URL', '/dashboard/'))

            if path == '/admin/login':
                if request.user.is_staff or request.user.is_superuser:
                    return HttpResponseRedirect('/admin/')
                return HttpResponseRedirect(getattr(settings, 'LOGIN_REDIRECT_URL', '/dashboard/'))

        return self.get_response(request)
