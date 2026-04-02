from django.urls import path

from . import views

urlpatterns = [
    # path('', views.index, name='index'),
    path('map', views.internet_map, name='internet-map'),
    path('map/api', views.internet_points_json, name="internet-map-json"),
    path('api/internet-point/<int:pk>/', views.internet_point_detail, name='internet-point-detail'),
    path('api/fiber-connections/', views.fiber_connection_json, name='fiber-connection-json'),

]
