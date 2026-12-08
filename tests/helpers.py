import datetime as dt
from datetime import timedelta

from django.utils import timezone

from apps.bookings.models import Booking

MONDAY = dt.date(2026, 12, 7)
SATURDAY = dt.date(2026, 12, 5)


def at(day, hhmm):
    h, m = map(int, hhmm.split(":"))
    return timezone.make_aware(dt.datetime.combine(day, dt.time(h, m)))


NOW = at(dt.date(2026, 12, 1), "09:00")


def hhmm(slots):
    return [timezone.localtime(s).strftime("%H:%M") for s in slots]


BASE_60 = [
    "10:00",
    "10:30",
    "11:00",
    "11:30",
    "12:00",
    "14:00",
    "14:30",
    "15:00",
    "15:30",
    "16:00",
    "16:30",
    "17:00",
    "17:30",
    "18:00",
]


def make_booking(user, service, start, end, status=Booking.Status.CONFIRMED):
    return Booking.objects.create(
        user=user, service=service, start=at(MONDAY, start), end=at(MONDAY, end), status=status
    )


def future_booking(user, service, days=3, status=Booking.Status.CONFIRMED):
    start = (timezone.now() + timedelta(days=days)).replace(second=0, microsecond=0)
    return Booking.objects.create(
        user=user, service=service, start=start, end=start + timedelta(hours=1), status=status
    )


def tomorrow_at(hhmm_str):
    return at(timezone.localdate() + dt.timedelta(days=1), hhmm_str)
