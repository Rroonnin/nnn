"""core URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path

from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    path('pages/', include('apps.pages.urls')),
    path('gacs/', include('apps.gacs_dashboard.urls')),
    # path('', include('apps.dyn_dt.urls')),
    # path('', include('apps.dyn_api.urls')),
    # path('charts/', include('apps.charts.urls')),
    path("admin/", admin.site.urls),

    # Overwrite beberapa path
    path('', include('apps.adminlte_override.urls')),
    path('', include('admin_adminlte.urls')),

    # Raihan Defined
    path('complaint/', include('apps.complaint.urls')),
    path('assignment/', include('apps.assignment.urls')),
    path('broadcast/', include('apps.broadcast.urls')),
    path('user-profile/', include('apps.userprofile.urls')),
    path("grafana/", include("apps.grafana_handler.urls")),
    path('faq/', include('apps.knowledge.urls')),
    path('webpush/', include('webpush.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)