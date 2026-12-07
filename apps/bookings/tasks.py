from datetime import timedelta

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone

from .models import Booking


REMINDERS = (
    ("reminder_24h_sent", 2, 24, "Напоминаем: консультация состоится в ближайшие сутки."),
    ("reminder_2h_sent", 0, 2, "Напоминаем: консультация начнётся менее чем через два часа."),
)


def _send(booking, subject, intro):
    if not booking.user.email:
        return False
    start = timezone.localtime(booking.start)
    body = (
        f"{intro}\n\n"
        f"Услуга: {booking.service.name}\n"
        f"Дата и время: {start:%d.%m.%Y %H:%M}\n"
        f"Длительность: {booking.service.duration_minutes} мин\n"
    )
    send_mail(subject, body, None, [booking.user.email])
    return True


@shared_task
def send_booking_confirmation(booking_id):
    booking = Booking.objects.select_related("service", "user").filter(pk=booking_id).first()
    if Booking is None:
        return
    _send(
        booking,
        "Вы записаны на консультацию",
        "Ваша запись создана и ожидает подтверждения.",
    )


@shared_task
def send_reminders():
    now = timezone.now()
    sent = 0
    for flag, hours_from, hours_to, intro in REMINDERS:
        bookings = Booking.objects.filter(
            status=Booking.Status.CONFIRMED,
            start__gt=now + timedelta(hours=hours_from),
            start__lte=now + timedelta(hours=hours_to),
            **{flag: False},
        ).select_related("service", "user")

        for booking in bookings:
            claimed = Booking.objects.filter(pk=booking.pk, **{flag: False}).update(**{flag: True})
            if claimed and _send(booking, "Напоминание о консультации", intro):
                sent += 1
    return sent


@shared_task
def complete_past_bookings():
    return Booking.objects.filter(status=Booking.Status.CONFIRMED, end__lt=timezone.now()).update(
        status=Booking.Status.DONE
    )
