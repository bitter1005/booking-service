from datetime import time
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.bookings.models import WorkSchedule
from apps.catalog.models import Service

SERVICES = [
    {
        "slug": "initial-consultation",
        "name": "Первичная консультация",
        "description": "Короткий разговор: разберём вашу ситуацию и ответим на основные вопросы.",
        "duration_minutes": 30,
        "price": Decimal("0.00"),
    },
    {
        "slug": "case-assessment",
        "name": "Оценка ситуации и перечень документов",
        "description": "Оценим долги и имущество, подготовим список необходимых документов.",
        "duration_minutes": 60,
        "price": Decimal("3000.00"),
    },
    {
        "slug": "strategy-session",
        "name": "Разбор дела и стратегия",
        "description": "Подробный разбор дела и план дальнейших действий.",
        "duration_minutes": 90,
        "price": Decimal("5000.00"),
    },
]


class Command(BaseCommand):
    help = "Заполняет БД демо-данными: услуги и расписание (все данные вымышленные)"

    def handle(self, *args, **kwargs):
        for data in SERVICES:
            defaults = {k: v for k, v in data.items() if k != "slug"}
            Service.objects.update_or_create(slug=data["slug"], defaults=defaults)

        for weekday in range(5):
            WorkSchedule.objects.update_or_create(
                weekday=weekday,
                defaults={
                    "start_time": time(10, 0),
                    "end_time": time(19, 0),
                    "break_start": time(13, 0),
                    "break_end": time(14, 0),
                },
            )

        self.stdout.write(self.style.SUCCESS("Демо-данные созданы"))
