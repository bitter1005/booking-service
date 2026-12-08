from django.urls import path

from .views import ServiceDetailView, ServiceListView

app_name = "catalog"

urlpatterns = [
    path("", ServiceListView.as_view(), name="list"),
    path("<slug:slug>", ServiceDetailView.as_view(), name="detail"),
]
