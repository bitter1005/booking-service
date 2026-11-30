from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from .models import Booking, DayOff, WorkSchedule


ACTIVE_STATUSES = (Booking.Status.PENDING, Booking.Status.CONFIRMED)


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
