from django.urls import path

from .views import HomeView, MyBookingsView

app_name = "core"

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("my-bookings/", MyBookingsView.as_view(), name="my_bookings"),
]
