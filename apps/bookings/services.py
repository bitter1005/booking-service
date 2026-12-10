from datetime import datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, OperationalError, transaction
from django.utils import timezone

from .models import Booking, DayOff, WorkSchedule
from .tasks import send_booking_confirmation

ACTIVE_STATUSES = (Booking.Status.PENDING, Booking.Status.CONFIRMED)


class BookingError(Exception):
    """Базовая ошибка записи: текст можно показывать клиенту."""


class SlotUnavailableError(BookingError):
    """Время недоступно или уже занято."""


class BookingLimitError(BookingError):
    """У клиента слишком много активных записей."""


class CancellationNotAllowedError(BookingError):
    """Запись нельзя отменить или перенести."""


def _overlaps(a_start, a_end, b_start, b_end):
    return a_start < b_end and a_end > b_start


def get_free_slots(service, date, now=None):
    now = now or timezone.now()
    today = timezone.localdate(now)

    if date < today or date > today + timedelta(days=settings.BOOKING_HORIZON_DAYS):
        return []

    if DayOff.objects.filter(date=date).exists():
        return []

    schedule = WorkSchedule.objects.filter(weekday=date.weekday()).first()
    if schedule is None:
        return []

    def at(t):
        return timezone.make_aware(datetime.combine(date, t))

    day_start, day_end = at(schedule.start_time), at(schedule.end_time)
    duration = timedelta(minutes=service.duration_minutes)
    step = timedelta(minutes=settings.SLOT_STEP_MINUTES)

    break_range = None
    if schedule.break_start and schedule.break_end:
        break_range = (at(schedule.break_start), at(schedule.break_end))

    busy = list(
        Booking.objects.filter(
            status__in=ACTIVE_STATUSES,
            start__lt=day_end,
            end__gt=day_start,
        ).values_list("start", "end")
    )

    earliest = now + timedelta(minutes=settings.MIN_LEAD_TIME_MINUTES)

    slots = []
    start = day_start

    while start + duration <= day_end:
        end = start + duration
        if (
            start >= earliest
            and not (break_range and _overlaps(start, end, *break_range))
            and not any(_overlaps(start, end, b_start, b_end) for b_start, b_end in busy)
        ):
            slots.append(start)
        start += step
    return slots


def create_booking(user, service, start, now=None):

    now = now or timezone.now()

    active_count = Booking.objects.filter(
        user=user, status__in=ACTIVE_STATUSES, end__gt=now
    ).count()
    if active_count >= settings.MAX_ACTIVE_BOOKINGS:
        raise BookingLimitError(
            f"Достигнут лимит активных записей: {settings.MAX_ACTIVE_BOOKINGS}."
        )

    free = get_free_slots(service, timezone.localtime(start).date(), now=now)
    if start not in free:
        raise SlotUnavailableError("Это время недоступно. Выберите другой слот.")

    try:
        with transaction.atomic():
            booking = Booking.objects.create(
                user=user,
                service=service,
                start=start,
                end=start + timedelta(minutes=service.duration_minutes),
                status=Booking.Status.PENDING,
            )
    except (IntegrityError, OperationalError) as exc:
        is_deadlock = getattr(exc.__cause__, "sqlstate", None) == "40P01"
        if isinstance(exc, OperationalError) and not is_deadlock:
            raise
        raise SlotUnavailableError("Это время только что заняли. Выберите другой слот.") from exc

    booking_id = booking.pk
    transaction.on_commit(lambda: send_booking_confirmation.delay(booking_id))
    return booking


def can_cancel(booking, now=None):
    now = now or timezone.now()
    return booking.status in ACTIVE_STATUSES and booking.start - now >= timedelta(
        hours=settings.CANCEL_MIN_HOURS
    )


def ensure_can_cancel(booking, now=None):
    if not can_cancel(booking, now):
        raise CancellationNotAllowedError(
            "Запись можно отменить или перенести, пока она активна"
            f"и не позднее чем за {settings.CANCEL_MIN_HOURS} ч до начала."
        )


def cancel_booking(booking, now=None):
    now = now or timezone.now()
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        ensure_can_cancel(booking, now)
        booking.status = Booking.Status.CANCELLED
        booking.save(update_fields=["status"])
    return booking


def reschedule_booking(booking, new_start, now=None):
    now = now or timezone.now()
    with transaction.atomic():
        old = (
            Booking.objects.select_for_update(of=("self",))
            .select_related("service")
            .get(pk=booking.pk)
        )
        ensure_can_cancel(old, now)
        old.status = Booking.Status.CANCELLED
        old.save(update_fields=["status"])

        return create_booking(old.user, old.service, new_start, now=now)
