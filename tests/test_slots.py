import datetime as dt
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.bookings.models import Booking, DayOff, WorkSchedule
from apps.bookings.services import _overlaps, get_free_slots
from apps.catalog.models import Service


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


@pytest.fixture
def schedule(db):
    return WorkSchedule.objects.create(
        weekday=0,
        start_time=dt.time(10, 0),
        end_time=dt.time(19, 0),
        break_start=dt.time(13, 0),
        break_end=dt.time(14, 0),
    )


@pytest.fixture
def service_60(db):
    return Service.objects.create(
        name="Консультация 60", slug="c60", duration_minutes=60, price=Decimal("3000")
    )


@pytest.fixture
def service_90(db):
    return Service.objects.create(
        name="Консультация 90", slug="c90", duration_minutes=90, price=Decimal("5000")
    )


@pytest.fixture
def client_user(db):
    return get_user_model().objects.create_user("client", "c@example.com", "pass12345")


def make_booking(user, service, start, end, status=Booking.Status.CONFIRMED):
    return Booking.objects.create(
        user=user, service=service, start=at(MONDAY, start), end=at(MONDAY, end), status=status
    )


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ((10, 11), (11, 12), False),
        ((10, 11), (12, 13), False),
        ((10, 12), (11, 13), True),
        ((10, 14), (11, 12), True),
        ((11, 12), (10, 14), True),
        ((10, 11), (10, 11), True),
    ],
)
def test_overlaps(a, b, expected):
    assert _overlaps(*a, *b) is expected


def test_regular_monday(schedule, service_60):
    assert hhmm(get_free_slots(service_60, MONDAY, now=NOW)) == BASE_60


def test_90_minute_service(schedule, service_90):
    slots = hhmm(get_free_slots(service_90, MONDAY, now=NOW))
    assert "11:30" in slots
    assert "12:00" not in slots
    assert slots[-1] == "17:30"


def test_no_schedule_for_weekday(schedule, service_60):
    assert get_free_slots(service_60, SATURDAY, now=NOW) == []


def test_day_off(schedule, service_60):
    DayOff.objects.create(date=MONDAY, reason="Отпуск")
    assert get_free_slots(service_60, MONDAY, now=NOW) == []


def test_pending_booking_blocks_overlapping_slots(schedule, service_60, client_user):
    make_booking(client_user, service_60, "11:00", "12:00", Booking.Status.PENDING)
    slots = hhmm(get_free_slots(service_60, MONDAY, now=NOW))
    assert not {"10:30", "11:00", "11:30"} & set(slots)
    assert "10:00" in slots
    assert "12:00" in slots


@pytest.mark.parametrize("status", [Booking.Status.CANCELLED, Booking.Status.DONE])
def test_inactive_booking_does_not_block(schedule, service_60, client_user, status):
    make_booking(client_user, service_60, "11:00", "12:00", status)
    assert hhmm(get_free_slots(service_60, MONDAY, now=NOW)) == BASE_60


def test_past_date(schedule, service_60):
    assert get_free_slots(service_60, dt.date(2026, 11, 30), now=NOW) == []


def test_beyond_booking_horizon(schedule, service_60):
    assert get_free_slots(service_60, dt.date(2027, 1, 4), now=NOW) == []
    assert get_free_slots(service_60, dt.date(2026, 12, 28), now=NOW) != []


def test_min_lead_time_today(schedule, service_60):
    now = at(MONDAY, "15:10")
    assert hhmm(get_free_slots(service_60, MONDAY, now=now)) == ["16:30", "17:00", "17:30", "18:00"]


def test_service_longer_than_work_day(schedule, db):
    long_service = Service.objects.create(
        name="Очень долго", slug="long", duration_minutes=600, price=Decimal("1")
    )
    assert get_free_slots(long_service, MONDAY, now=NOW) == []


def test_three_queries_only(schedule, service_60, django_assert_num_queries):
    with django_assert_num_queries(3):
        get_free_slots(service_60, MONDAY, now=NOW)
