from django.urls import path

from .views import SlotsView

app_name = "bookings"

urlpatterns = [
    path("book/<slug:slug>/", SlotsView.as_view(), name="slots"),
]
