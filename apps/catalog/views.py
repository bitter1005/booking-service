from django.views.generic import DetailView, ListView

from .models import Service


class ActiveServicesMixin:
    def get_queryset(self):
        return Service.objects.filter(is_active=True)


class ServiceListView(ActiveServicesMixin, ListView):
    template_name = "catalog/service_list.html"
    context_object_name = "services"


class ServiceDetailView(ActiveServicesMixin, DetailView):
    template_name = "catalog/service_detail.html"
    context_object_name = "service"
