from django.urls import path

from .views import SlotsView, CreateBookingView

app_name = "bookings"

urlpatterns = [
    path("book/<slug:slug>/", SlotsView.as_view(), name="slots"),
    path("book/<slug:slug>/create/", CreateBookingView.as_view(), name="create"),
]
