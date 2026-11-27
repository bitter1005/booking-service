from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView


class HomeView(TemplateView):
    template_name = "home.html"


class MyBookingsView(LoginRequiredMixin, TemplateView):
    template_name = "core/my_bookings.html"
