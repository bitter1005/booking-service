from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView

from apps.catalog.models import Service
from apps.catalog.views import ActiveServicesMixin

from .forms import SlotDateForm, SlotStartForm
from .services import BookingError, get_free_slots, create_booking


class SlotsView(ActiveServicesMixin, DetailView):
    template_name = "bookings/slots.html"
    context_object_name = "service"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        last_day = today + timedelta(days=settings.BOOKING_HORIZON_DAYS)

        selected, error = today, None
        if "date" in self.request.GET:
            form = SlotDateForm(self.request.GET)
            if form.is_valid():
                selected = form.cleaned_data["date"]
                if not today <= selected <= last_day:
                    error = f"Выберите дату с {today:%d.%m.%Y} по {last_day:%d.%m.%Y}."
            else:
                error = "Введите корректную дату."

        context.update(
            selected_date=selected,
            min_date=today,
            max_date=last_day,
            error=error,
            slots=[] if error else get_free_slots(self.object, selected),
        )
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

        messages.success(request, "Вы записаны! Мастер подтвердит запись.")
        return redirect("core:my_bookings")
