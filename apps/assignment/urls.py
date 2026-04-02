from django.urls import path
from . import views

urlpatterns = [
    path('new/', views.create_assignment, name='create_assignment'),
    path('list/', views.assignment_list, name='assignment_list'),
    path('<int:id>/remove/', views.assignment_remove, name='assignment_remove'),
    path('<int:id>/update/', views.assignment_update, name='assignment_update'),
    path('<int:id>/detail/', views.assignment_detail, name='assignment_detail'),
    path('<int:id>/technician-approve/', views.technician_approve, name='assignment_approve'),

    path('<int:id>/progress', views.view_tracker, name='assignment_progress'),
    path('<int:id>/progress/form', views.create_tracker, name='create_progress'),
]
