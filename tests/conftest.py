import datetime as dt
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.bookings.models import WorkSchedule
from apps.catalog.models import Service

from config.celery import app as celery_app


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


@pytest.fixture
def other_user(db):
    return get_user_model().objects.create_user("other", "o@example.com", "pass12345")


@pytest.fixture(autouse=True)
def celery_eager():
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    yield
    celery_app.conf.task_always_eager = False


@pytest.fixture
def week_schedule(db):
    for weekday in range(7):
        WorkSchedule.objects.create(
            weekday=weekday,
            start_time=dt.time(10, 0),
            end_time=dt.time(19, 0),
            break_start=dt.time(13, 0),
            break_end=dt.time(14, 0),    
        )

