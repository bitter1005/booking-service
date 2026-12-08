from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.db.models import F, Func, Q


class WorkSchedule(models.Model):
    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Понедельник"
        TUESDAY = 1, "Вторник"
        WEDNESDAY = 2, "Среда"
        THURSDAY = 3, "Четверг"
        FRIDAY = 4, "Пятница"
        SATURDAY = 5, "Суббота"
        SUNDAY = 6, "Воскресенье"

    weekday = models.PositiveSmallIntegerField("день недели", choices=Weekday.choices, unique=True)
    start_time = models.TimeField("начало работы")
    end_time = models.TimeField("конец работы")
    break_start = models.TimeField("начало перерыва", null=True, blank=True)
    break_end = models.TimeField("конец перерыва", null=True, blank=True)

    class Meta:
        verbose_name = "рабочий день"
        verbose_name_plural = "расписание"
        ordering = ["weekday"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="schedule_end_after_start",
            ),
            models.CheckConstraint(
                condition=(
                    Q(break_start__isnull=True, break_end__isnull=True)
                    | Q(
                        break_start__isnull=False,
                        break_end__isnull=False,
                        break_end__gt=F("break_start"),
                        break_start__gte=F("start_time"),
                        break_end__lte=F("end_time"),
                    )
                ),
                name="schedule_break_valid",
            ),
        ]

    def __str__(self):
        return f"{self.get_weekday_display()} {self.start_time:%H:%M}-{self.end_time:%H:%M}"


class DayOff(models.Model):
    date = models.DateField("дата", unique=True)
    reason = models.CharField("причина", max_length=200, blank=True)

    class Meta:
        verbose_name = "выходной"
        verbose_name_plural = "выходные"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date:%d.%m.%Y}"


class TsTzRange(Func):
    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает подтверждения"
        CONFIRMED = "confirmed", "Подтверждена"
        CANCELLED = "cancelled", "Отменена"
        DONE = "done", "Выполнена"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
        verbose_name="клиент",
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.PROTECT,
        related_name="bookings",
        verbose_name="услуга",
    )
    start = models.DateTimeField("начало")
    end = models.DateTimeField("конец")
    status = models.CharField(
        "статус", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField("создана", auto_now_add=True)
    reminder_24h_sent = models.BooleanField(default=False)
    reminder_2h_sent = models.BooleanField(default=False)

    class Meta:
        verbose_name = "запись"
        verbose_name_plural = "записи"
        ordering = ["start"]
        indexes = [models.Index(fields=["start", "status"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(end__gt=F("start")),
                name="booking_end_after_start",
            ),
            ExclusionConstraint(
                name="booking_no_overlap",
                expressions=[
                    (TsTzRange("start", "end", RangeBoundary()), RangeOperators.OVERLAPS),
                ],
                condition=Q(status__in=["pending", "confirmed"]),
            ),
        ]

    def __str__(self):
        return f"{self.user} / {self.service} / {self.start:%d.%m.%Y %H:%M}"
