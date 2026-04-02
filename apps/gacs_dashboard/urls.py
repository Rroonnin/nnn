from django.urls import path

from . import views


urlpatterns = [
    path('', views.index, name='gacs-dashboard'),
    path('manage-device/<int:pk>/', views.manage_device, name='gacs-manage-device'),
]
