from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('', views.public_landing, name='public_landing'),
    path('dashboard/', views.index, name='dashboard'),

]