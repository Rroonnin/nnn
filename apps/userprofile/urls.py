from django.urls import path
from . import views

urlpatterns = [
    path('<int:id>/update', views.userprofile_update, name='userprofile_update'),
    path('<int:id>/detail', views.userprofile_detail, name='userprofile_detail'),
]
