# apps/knowledge/urls.py

from django.urls import path
from . import views

urlpatterns = [
    # Publik
    path('',                        views.knowledge_list,           name='knowledge_list'),
    path('artikel/<int:id>/',       views.knowledge_detail_public,  name='knowledge_detail'),
    path('artikel/<int:id>/feedback/',  views.knowledge_feedback,   name='knowledge_feedback'),
    path('suggest/',                views.knowledge_suggest,        name='knowledge_suggest'),

    # Kelola
    path('manage/',                 views.knowledge_manage,         name='knowledge_manage'),
    path('new/',                    views.knowledge_create,         name='knowledge_create'),
    path('<int:id>/edit/',          views.knowledge_update,         name='knowledge_update'),
    path('<int:id>/remove/',        views.knowledge_remove,         name='knowledge_remove'),
]
