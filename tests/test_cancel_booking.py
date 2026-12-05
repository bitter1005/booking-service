import pytest

from apps.bookings.models import Booking
from apps.bookings.services import (
    CancellationNotAllowedError,
    SlotUnavailableError,
    can_cancel,
    cancel_booking,
    get_free_slots,
    reschedule_booking,
)
from tests.helpers import MONDAY, NOW, at, hhmm, make_booking


def test_can_cancel_boundaries(service_60, client_user):
    booking = make_booking(client_user, service_60, "11:00", "12:00")
    assert can_cancel(booking, now=at(MONDAY, "08:00")) is True
    assert can_cancel(booking, now=at(MONDAY, "09:00")) is True
    assert can_cancel(booking, now=at(MONDAY, "09:01")) is False


@pytest.mark.parametrize("status", [Booking.Status.CANCELLED, Booking.Status.DONE])
def test_cannot_cancel_inactive(service_60, client_user, status):
    booking = make_booking(client_user, service_60, "11:00", "12:00", status)
    assert can_cancel(booking, now=NOW) is False


def test_cancel_frees_slot(schedule, service_60, client_user):
    booking = make_booking(client_user, service_60, "11:00", "12:00")
    assert "11:00" not in hhmm(get_free_slots(service_60, MONDAY, now=NOW))

    cancel_booking(booking, now=NOW)

    booking.refresh_from_db()
    assert booking.status == Booking.Status.CANCELLED
    assert "11:00" in hhmm(get_free_slots(service_60, MONDAY, now=NOW))


def test_cancel_too_late(service_60, client_user):
    booking = make_booking(client_user, service_60, "11:00", "12:00")
    with pytest.raises(CancellationNotAllowedError):
        cancel_booking(booking, now=at(MONDAY, "10:00"))
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CONFIRMED


def test_cancel_rereads_fresh_status(service_60, client_user):
    booking = make_booking(client_user, service_60, "11:00", "12:00")
    Booking.objects.filter(pk=booking.pk).update(status=Booking.Status.DONE)
    with pytest.raises(CancellationNotAllowedError):
        cancel_booking(booking, now=NOW)


def test_reschedule_to_free_slot(schedule, service_60, client_user):
    old = make_booking(client_user, service_60, "11:00", "12:00")
    new = reschedule_booking(old, at(MONDAY, "15:00"), now=NOW)

    old.refresh_from_db()
    assert old.status == Booking.Status.CANCELLED
    assert new.status == Booking.Status.PENDING
    assert new.start == at(MONDAY, "15:00")
    assert (new.user, new.service) == (client_user, service_60)


def test_reschedule_to_taken_slot_keeps_old_booking(schedule, service_60, client_user, other_user):
    old = make_booking(client_user, service_60, "11:00", "12:00")
    make_booking(other_user, service_60, "15:00", "16:00")

    with pytest.raises(SlotUnavailableError):
        reschedule_booking(old, at(MONDAY, "15:00"), now=NOW)

    old.refresh_from_db()
    assert old.status == Booking.Status.CONFIRMED
    assert Booking.objects.count() == 2


def test_reschedule_overlapping_own_old_booking(schedule, service_60, client_user):
    old = make_booking(client_user, service_60, "11:00", "12:00")
    new = reschedule_booking(old, at(MONDAY, "11:30"), now=NOW)
    assert new.start == at(MONDAY, "11:30")


def test_reschedule_when_limit_reached(schedule, service_60, client_user, settings):
    settings.MAX_ACTIVE_BOOKINGS = 1
    old = make_booking(client_user, service_60, "11:00", "12:00")
    new = reschedule_booking(old, at(MONDAY, "15:00"), now=NOW)
    assert new.pk is not None


def test_reschedule_too_late(schedule, service_60, client_user):
    old = make_booking(client_user, service_60, "11:00", "12:00")
    with pytest.raises(CancellationNotAllowedError):
        reschedule_booking(old, at(MONDAY, "15:00"), now=at(MONDAY, "10:00"))
