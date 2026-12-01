import datetime as dt
import threading

import pytest
from django.db import IntegrityError, connection, transaction

from apps.bookings.models import Booking
from apps.bookings.services import (
    BookingLimitError,
    SlotUnavailableError,
    create_booking,
)
from tests.helpers import MONDAY, NOW, at, make_booking


def test_creates_pending_booking(schedule, service_60, client_user):
    booking = create_booking(client_user, service_60, at(MONDAY, "11:00"), now=NOW)
    assert booking.status == Booking.Status.PENDING
    assert booking.end == at(MONDAY, "12:00")
    assert Booking.objects.count() == 1


@pytest.mark.parametrize(
    "start",
    [
        at(dt.date(2026, 11, 30), "10:00"),
        at(MONDAY, "10:15"),
        at(MONDAY, "13:00"),
        at(MONDAY, "09:00"),
    ],
    ids=["past", "off-grid", "break", "before-open"],
)
def test_unavailable_start_rejected(schedule, service_60, client_user, start):
    with pytest.raises(SlotUnavailableError):
        create_booking(client_user, service_60, start, now=NOW)
    assert Booking.objects.count() == 0


def test_occupied_slot_rejected(schedule, service_60, client_user, other_user):
    make_booking(other_user, service_60, "11:00", "12:00")
    with pytest.raises(SlotUnavailableError):
        create_booking(client_user, service_60, at(MONDAY, "11:00"), now=NOW)


def test_cancelled_booking_frees_slot(schedule, service_60, client_user, other_user):
    make_booking(other_user, service_60, "11:00", "12:00", Booking.Status.CANCELLED)
    booking = create_booking(client_user, service_60, at(MONDAY, "11:00"), now=NOW)
    assert booking.pk is not None


def test_active_bookings_limit(schedule, service_60, client_user, settings):
    settings.MAX_ACTIVE_BOOKINGS = 2
    create_booking(client_user, service_60, at(MONDAY, "10:00"), now=NOW)
    create_booking(client_user, service_60, at(MONDAY, "11:00"), now=NOW)
    with pytest.raises(BookingLimitError):
        create_booking(client_user, service_60, at(MONDAY, "14:00"), now=NOW)


def test_cancelled_bookings_do_not_count_to_limit(schedule, service_60, client_user, settings):
    settings.MAX_ACTIVE_BOOKINGS = 1
    make_booking(client_user, service_60, "10:00", "11:00", Booking.Status.CANCELLED)
    booking = create_booking(client_user, service_60, at(MONDAY, "14:00"), now=NOW)
    assert booking.pk is not None


def test_db_rejects_overlapping_active_bookings(schedule, service_60, client_user, other_user):
    make_booking(client_user, service_60, "11:00", "12:00")
    with pytest.raises(IntegrityError), transaction.atomic():
        make_booking(other_user, service_60, "11:30", "12:30")


def test_db_allows_adjacent_bookings(schedule, service_60, client_user, other_user):
    make_booking(client_user, service_60, "11:00", "12:00")
    make_booking(other_user, service_60, "12:00", "13:00")
    assert Booking.objects.count() == 2


def test_db_cancelled_booking_does_not_block(schedule, service_60, client_user, other_user):
    make_booking(client_user, service_60, "11:00", "12:00", Booking.Status.CANCELLED)
    make_booking(other_user, service_60, "11:00", "12:00")
    assert Booking.objects.count() == 2


@pytest.mark.django_db(transaction=True)
def test_two_clients_one_slot(schedule, service_60, client_user, other_user):
    start = at(MONDAY, "11:00")
    barrier = threading.Barrier(2)
    results = []

    def worker(user):
        try:
            barrier.wait()  # оба потока стартуют одновременно
            create_booking(user, service_60, start, now=NOW)
            results.append("ok")
        except SlotUnavailableError:
            results.append("busy")
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(u,)) for u in (client_user, other_user)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results) == ["busy", "ok"]
    assert Booking.objects.count() == 1
