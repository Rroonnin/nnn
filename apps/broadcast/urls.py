from django.urls import path
from . import views

urlpatterns = [
    path('new/', views.create_broadcast, name='create_broadcast'),
    path('list/', views.broadcast_list, name='broadcast_list'),
    path('<int:id>/remove/', views.broadcast_remove, name='broadcast_remove'),
    path('<int:id>/update/', views.broadcast_update, name='broadcast_update'),
    path('<int:id>/detail/', views.broadcast_detail, name='broadcast_detail'),

]
