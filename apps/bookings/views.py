from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from django.views.generic import DetailView

from apps.catalog.views import ActiveServicesMixin

from .forms import SlotDateForm
from .services import get_free_slots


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
