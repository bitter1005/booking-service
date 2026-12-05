from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, ListView

from apps.catalog.models import Service
from apps.catalog.views import ActiveServicesMixin

from .forms import SlotDateForm, SlotStartForm
from .models import Booking
from .services import (
    ACTIVE_STATUSES,
    BookingError,
    CancellationNotAllowedError,
    can_cancel,
    cancel_booking,
    create_booking,
    ensure_can_cancel,
    get_free_slots,
    reschedule_booking,
)


def build_slots_context(service, params):
    today = timezone.localdate()
    last_day = today + timedelta(days=settings.BOOKING_HORIZON_DAYS)

    selected, error = today, None
    if "date" in params:
        form = SlotDateForm(params)
        if form.is_valid():
            selected = form.cleaned_data["date"]
            if not today <= selected <= last_day:
                error = f"Выберите дату с {today:%d.%m.%Y} по {last_day:%d.%m.%Y}."
        else:
            error = "Введите корректную дату."

    return {
        "selected_date": selected,
        "min_date": today,
        "max_date": last_day,
        "error": error,
        "slots": [] if error else get_free_slots(service, selected),
    }


class SlotsView(ActiveServicesMixin, DetailView):
    template_name = "bookings/slots.html"
    context_object_name = "service"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(build_slots_context(self.object, self.request.GET))
        return context


class CreateBookingView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, slug):
        service = get_object_or_404(Service, slug=slug, is_active=True)
        slots_url = reverse("bookings:slots", args=[service.slug])

        form = SlotStartForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Некорректное время записи.")
            return redirect(slots_url)

        start = form.cleaned_data["start"]
        try:
            create_booking(request.user, service, start)
        except BookingError as exc:
            messages.error(request, str(exc))
            day = timezone.localtime(start).date()
            return redirect(f"{slots_url}?date={day:%Y-%m-%d}")

        messages.success(request, "Запись потверждена.")
        return redirect("bookings:my")


class MyBookingsView(LoginRequiredMixin, ListView):
    template_name = "bookings/my_bookings.html"
    context_object_name = "bookings"

    def get_queryset(self):
        return Booking.objects.filter(user=self.request.user).select_related("service")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        now = timezone.now()

        upcoming, history = [], []
        for booking in context["bookings"]:
            booking.cancellable = can_cancel(booking, now)
            if booking.status in ACTIVE_STATUSES and booking.end > now:
                upcoming.append(booking)
            else:
                history.append(booking)

        context["upcoming"] = sorted(upcoming, key=lambda b: b.start)
        context["history"] = sorted(history, key=lambda b: b.start, reverse=True)
        return context


class CancelBookingView(LoginRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        booking = get_object_or_404(Booking, pk=pk, user=request.user)
        try:
            cancel_booking(booking)
        except BookingError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, "Запись отменена.")
        return redirect("bookings:my")


class RescheduleView(LoginRequiredMixin, View):
    template_name = "bookings/reschedule.html"

    def get_booking(self, request, pk):
        return get_object_or_404(
            Booking.objects.select_related("service"), pk=pk, user=self.request.user
        )

    def get(self, request, pk):
        booking = self.get_booking(request, pk)
        try:
            ensure_can_cancel(booking)
        except CancellationNotAllowedError as exc:
            messages.error(request, str(exc))
            return redirect("bookings:my")

        context = {
            "booking": booking,
            "service": booking.service,
            **build_slots_context(booking.service, request.GET),
        }
        return render(request, self.template_name, context)

    def post(self, request, pk):
        booking = self.get_booking(self.request, pk)
        reschedule_url = reverse("bookings:reschedule", args=[booking.pk])

        form = SlotStartForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Некорректное время записи.")
            return redirect(reschedule_url)

        start = form.cleaned_data["start"]
        try:
            reschedule_booking(booking, start)
        except CancellationNotAllowedError as exc:
            messages.error(request, str(exc))
            return redirect("bookings:my")
        except BookingError as exc:
            messages.error(request, str(exc))
            day = timezone.localdate(start).date()
            return redirect(f"{reschedule_url}?date={day:%Y-%m-%d}")

        messages.success(request, "Запись перенесена. Ожидание подтверждения нового времени.")
        return redirect("bookings:my")
