from django.db import models
from django.db.models import Q


class Service(models.Model):
    name = models.CharField("название", max_length=120)
    slug = models.SlugField("slug", unique=True)
    description = models.TextField("описание", blank=True)
    duration_minutes = models.PositiveSmallIntegerField("длительность (мин)")
    price = models.DecimalField("цена", max_digits=8, decimal_places=2)
    is_active = models.BooleanField("активна", default=True)

    class Meta:
        verbose_name = "услуга"
        verbose_name_plural = "услуги"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(duration_minutes__gt=0),
                name="service_duration_positive",
            ),
            models.CheckConstraint(
                condition=Q(price__gte=0),
                name="service_price_non_negative",
            ),
        ]

    def __str__(self):
        return self.name
