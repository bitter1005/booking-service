from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.bookings.models import Booking
from apps.bookings.services import create_booking
from apps.bookings.tasks import complete_past_bookings, send_reminders
from tests.helpers import MONDAY, NOW, at


def booking_in(user, service, hours, status=Booking.Status.CONFIRMED):
    start = timezone.now() + timedelta(hours=hours)
    return Booking.objects.create(
        user=user, service=service, start=start, end=start + timedelta(hours=1), status=status
    )


def test_confirmation_sent_after_commit(
    schedule, service_60, client_user, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        create_booking(client_user, service_60, at(MONDAY, "11:00"), now=NOW)
    assert len(callbacks) == 1, "on_commit не зарегистрирован"
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["c@example.com"]
    assert "Вы записаны" in mail.outbox[0].subject


def test_no_email_no_letter(schedule, service_60, client_user, django_capture_on_commit_callbacks):
    client_user.email = ""
    client_user.save()
    with django_capture_on_commit_callbacks(execute=True):
        create_booking(client_user, service_60, at(MONDAY, "11:00"), now=NOW)
    assert mail.outbox == []


def test_24h_reminder_sent_and_flag_set(service_60, client_user):
    booking = booking_in(client_user, service_60, hours=20)
    assert send_reminders() == 1
    booking.refresh_from_db()
    assert booking.reminder_24h_sent is True
    assert booking.reminder_2h_sent is False
    assert len(mail.outbox) == 1


def test_reminder_not_sent_twice(service_60, client_user):
    booking_in(client_user, service_60, hours=20)
    send_reminders()
    send_reminders()
    assert len(mail.outbox) == 1


def test_booking_within_2h_gets_only_2h_reminder(service_60, client_user):
    booking = booking_in(client_user, service_60, hours=1.5)
    send_reminders()
    booking.refresh_from_db()
    assert booking.reminder_2h_sent is True
    assert booking.reminder_24h_sent is False
    assert len(mail.outbox) == 1


@pytest.mark.parametrize(
    ("hours", "status"),
    [
        (20, Booking.Status.PENDING),
        (20, Booking.Status.CANCELLED),
        (74, Booking.Status.CONFIRMED),
    ],
    ids=["pending", "cancelled", "too-far"],
)
def test_no_reminder(service_60, client_user, hours, status):
    booking_in(client_user, service_60, hours=hours, status=status)
    assert send_reminders() == 0
    assert mail.outbox == []


def test_complete_past_bookings(service_60, client_user):
    past = booking_in(client_user, service_60, hours=-3)
    future = booking_in(client_user, service_60, hours=5)
    pending = booking_in(client_user, service_60, hours=10, status=Booking.Status.PENDING)

    assert complete_past_bookings() == 1

    for booking in (past, future, pending):
        booking.refresh_from_db()
    assert past.status == Booking.Status.DONE
    assert future.status == Booking.Status.CONFIRMED
    assert pending.status == Booking.Status.PENDING
