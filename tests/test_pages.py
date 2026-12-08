from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.bookings.models import Booking, DayOff
from apps.catalog.models import Service
from tests.helpers import tomorrow_at

pytestmark = pytest.mark.django_db

User = get_user_model()
STRONG = "S3cure-pass-91"


def register_data(**overrides):
    data = {
        "username": "newuser",
        "email": "new@example.com",
        "password1": STRONG,
        "password2": STRONG,
    }
    return {**data, **overrides}


def test_register_creates_user_and_logs_in(client):
    response = client.post(reverse("users:register"), register_data(), follow=True)

    assert User.objects.filter(username="newuser").exists()
    assert response.context["user"].is_authenticated
    assert [str(m) for m in response.context["messages"]] == ["Аккаунт создан, добро пожаловать!"]


def test_register_duplicate_email_case_insensitive(client, client_user):
    data = register_data(username="second", email="C@EXAMPLE.COM")
    response = client.post(reverse("users:register"), data)

    assert response.status_code == 200
    assert "email" in response.context["form"].errors
    assert not User.objects.filter(username="second").exists()


def test_register_weak_password(client):
    data = register_data(password1="12345678", password2="12345678")
    response = client.post(reverse("users:register"), data)

    assert response.context["form"].errors
    assert not User.objects.filter(username="newuser").exists()


def test_login_wrong_password(client, client_user):
    response = client.post(reverse("users:login"), {"username": "client", "password": "wrong"})

    assert response.status_code == 200
    assert response.context["form"].non_field_errors()


def test_login_success_redirects_home(client, client_user):
    response = client.post(reverse("users:login"), {"username": "client", "password": "pass12345"})

    assert response.status_code == 302
    assert response.url == reverse("core:home")


def test_authenticated_user_is_redirected_from_login(client, client_user):
    client.force_login(client_user)
    assert client.get(reverse("users:login")).status_code == 302


def test_logout_only_post(client, client_user):
    client.force_login(client_user)

    assert client.get(reverse("users:logout")).status_code == 405
    assert client.post(reverse("users:logout")).status_code == 302
    assert "_auth_user_id" not in client.session


def test_hidden_service_is_not_listed_and_404(client, service_60):
    service_60.is_active = False
    service_60.save()

    response = client.get(reverse("catalog:list"))
    assert service_60 not in response.context["services"]
    assert client.get(reverse("catalog:detail", args=[service_60.slug])).status_code == 404


def test_free_service_price_label(client):
    Service.objects.create(name="Бесплатная", slug="free", duration_minutes=30, price=Decimal("0"))
    response = client.get(reverse("catalog:list"))
    assert "Бесплатно" in response.content.decode()


def slots_url(service, day=None):
    url = reverse("bookings:slots", args=[service.slug])
    return f"{url}?date={day:%Y-%m-%d}" if day else url


def tomorrow():
    return timezone.localdate() + timedelta(days=1)


def test_slots_page_guest_sees_login_prompt(client, week_schedule, service_60):
    content = client.get(slots_url(service_60, tomorrow())).content.decode()

    assert "Войдите" in content
    assert 'name="start"' not in content


def test_slots_page_user_sees_slot_forms(client, week_schedule, service_60, client_user):
    client.force_login(client_user)
    content = client.get(slots_url(service_60, tomorrow())).content.decode()

    assert 'name="start"' in content


def test_slots_page_invalid_date_is_not_500(client, week_schedule, service_60):
    response = client.get(slots_url(service_60) + "?date=abc")

    assert response.status_code == 200
    assert "Введите корректную дату" in response.content.decode()


def test_slots_page_day_off(client, week_schedule, service_60):
    DayOff.objects.create(date=tomorrow(), reason="Отпуск")
    content = client.get(slots_url(service_60, tomorrow())).content.decode()

    assert "На этот день нет свободного времени" in content


def test_booking_slot_creates_booking(client, week_schedule, service_60, client_user):
    client.force_login(client_user)
    start = tomorrow_at("10:00")

    response = client.post(
        reverse("bookings:create", args=[service_60.slug]),
        {"start": start.isoformat()},
        follow=True,
    )

    assert response.redirect_chain[-1][0] == reverse("bookings:my")
    booking = Booking.objects.get()
    assert (booking.user, booking.start, booking.status) == (
        client_user,
        start,
        Booking.Status.PENDING,
    )


def test_booking_taken_slot_shows_error(client, week_schedule, service_60, client_user, other_user):
    start = tomorrow_at("10:00")
    Booking.objects.create(
        user=other_user,
        service=service_60,
        start=start,
        end=start + timedelta(hours=1),
        status=Booking.Status.CONFIRMED,
    )
    client.force_login(client_user)

    response = client.post(
        reverse("bookings:create", args=[service_60.slug]),
        {"start": start.isoformat()},
        follow=True,
    )

    assert Booking.objects.count() == 1
    assert [m.level_tag for m in response.context["messages"]] == ["danger"]


def test_booking_guest_redirected_to_login(client, week_schedule, service_60):
    start = tomorrow_at("10:00")
    response = client.post(
        reverse("bookings:create", args=[service_60.slug]), {"start": start.isoformat()}
    )

    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login"))
    assert Booking.objects.count() == 0


def test_booking_create_get_not_allowed(client, service_60, client_user):
    client.force_login(client_user)
    assert client.get(reverse("bookings:create", args=[service_60.slug])).status_code == 405


def test_full_user_journey(client, week_schedule, service_60):
    client.post(reverse("users:register"), register_data())
    client.post(
        reverse("bookings:create", args=[service_60.slug]),
        {"start": tomorrow_at("10:00").isoformat()},
    )

    response = client.get(reverse("bookings:my"))
    assert len(response.context["upcoming"]) == 1
    booking = response.context["upcoming"][0]
    assert booking.cancellable

    client.post(reverse("bookings:cancel", args=[booking.pk]))
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CANCELLED

    response = client.get(reverse("bookings:my"))
    assert response.context["upcoming"] == []
    assert len(response.context["history"]) == 1
