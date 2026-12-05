import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.bookings.models import Booking
from tests.helpers import future_booking

pytestmark = pytest.mark.django_db


def test_guest_redirected_to_login(client):
    response = client.get(reverse("bookings:my"))
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("users:login"))


def test_user_sees_only_own_bookings(client, service_60, client_user, other_user):
    future_booking(client_user, service_60, days=3)
    future_booking(other_user, service_60, days=4)
    client.force_login(client_user)

    response = client.get(reverse("bookings:my"))

    assert response.status_code == 200
    assert [b.user for b in response.context["bookings"]] == [client_user]


def test_my_bookings_query_count_does_not_grow(client, service_60, client_user):
    client.force_login(client_user)
    url = reverse("bookings:my")

    def count_queries():
        with CaptureQueriesContext(connection) as ctx:
            client.get(url)
        return len(ctx)

    future_booking(client_user, service_60, days=3)
    before = count_queries()
    for days in (4, 5, 6):
        future_booking(client_user, service_60, days=days)

    assert count_queries() == before


def test_cancel_requires_post(client, service_60, client_user):
    booking = future_booking(client_user, service_60)
    client.force_login(client_user)
    assert client.get(reverse("bookings:cancel", args=[booking.pk])).status_code == 405


def test_cancel_own_booking(client, service_60, client_user):
    booking = future_booking(client_user, service_60)
    client.force_login(client_user)

    response = client.post(reverse("bookings:cancel", args=[booking.pk]))

    assert response.status_code == 302
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CANCELLED


def test_cancel_other_users_booking_is_404(client, service_60, client_user, other_user):
    booking = future_booking(other_user, service_60)
    client.force_login(client_user)

    response = client.post(reverse("bookings:cancel", args=[booking.pk]))

    assert response.status_code == 404
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CONFIRMED


def test_reschedule_page_of_other_users_booking_is_404(client, service_60, client_user, other_user):
    booking = future_booking(other_user, service_60)
    client.force_login(client_user)
    assert client.get(reverse("bookings:reschedule", args=[booking.pk])).status_code == 404
