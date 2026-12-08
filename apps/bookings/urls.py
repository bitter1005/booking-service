from django.urls import path

from .views import (
    CancelBookingView,
    CreateBookingView,
    MyBookingsView,
    RescheduleView,
    SlotsView,
)

app_name = "bookings"

urlpatterns = [
    path("book/<slug:slug>/", SlotsView.as_view(), name="slots"),
    path("book/<slug:slug>/create/", CreateBookingView.as_view(), name="create"),
    path("my-bookings/", MyBookingsView.as_view(), name="my"),
    path("bookings/<int:pk>/cancel/", CancelBookingView.as_view(), name="cancel"),
    path("bookings/<int:pk>/reschedule/", RescheduleView.as_view(), name="reschedule"),
]
