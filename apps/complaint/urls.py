from django.urls import path
from . import views

urlpatterns = [
    path('webpush/test', views.webpush_send_test, name='complaint_webpush_test'),

    path('public/new', views.public_complaint_create, name='public_complaint_create'),
    path('public/success/<str:ticket_code>', views.public_complaint_success, name='public_complaint_success'),
    path('public/status', views.public_complaint_status, name='public_complaint_status'),

    path('unverified/list', views.unverified_complaint_list, name='unverified_complaint_list'),
    path('unverified/<int:id>/detail', views.unverified_complaint_detail, name='unverified_complaint_detail'),
    path('unverified/<int:id>/verify', views.unverified_complaint_verify, name='unverified_complaint_verify'),
    path('unverified/<int:id>/reject', views.unverified_complaint_reject, name='unverified_complaint_reject'),
    path('unverified/<int:id>/convert', views.unverified_complaint_convert, name='unverified_complaint_convert'),

    path('new', views.create_complaint, name='create_complaint'),
    path('list', views.complaint_list, name='complaint_list'),
    path('<int:id>/remove', views.complaint_remove, name='complaint_remove'),
    path('<int:id>/update', views.complaint_update, name='complaint_update'),
    path('<int:id>/detail', views.complaint_detail, name='complaint_detail'),
    path('<int:id>/user-approve', views.user_approve, name='complaint_approve'),

    path('<int:id>/download-news', views.download_news, name='complaint_news_download'),
    path('<int:id>/download-assignment-letter', views.download_assignment_letter, name='complaint_assignment_letter_download'),
    path('<int:id>/download-official-memo', views.download_official_memo, name='complaint_official_memo_download'),
    path('<int:id>/download-document', views.download_document, name='complaint_document_download'),

    path('statistic/', views.index_statistics, name='complaint_statistic'),
]
