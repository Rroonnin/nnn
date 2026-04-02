from django.urls import path
from . import views

urlpatterns = [
    path("api/fetch-bandwidth", views.fetch_usage_api, name="fetch_bandwidth"),
    path("display-bandwidth", views.display_bandwidth, name="display_bandwidth"),
]
