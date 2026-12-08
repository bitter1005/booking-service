from django.contrib import admin, messages

from .models import Booking, DayOff, WorkSchedule


@admin.register(WorkSchedule)
class WorkScheduleAdmin(admin.ModelAdmin):
    list_display = ("weekday", "start_time", "end_time", "break_start", "break_end")


@admin.register(DayOff)
class DayOffAdmin(admin.ModelAdmin):
    list_display = ("date", "reason")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("start", "user", "service", "status")
    list_filter = ("status", "service")
    search_fields = ("user__username", "user__email")
    date_hierarchy = "start"
    list_select_related = ("user", "service")
    readonly_fields = ("created_at",)
    actions = ["confirm_bookings", "cancel_bookings", "complete_bookings"]

    @admin.action(description="Подтвердить выбранные записи")
    def confirm_bookings(self, request, queryset):
        updated = queryset.filter(status=Booking.Status.PENDING).update(
            status=Booking.Status.CONFIRMED
        )
        self.message_user(request, f"Подтверждено записей: {updated}.", messages.SUCCESS)

    @admin.action(description="Отменить выбранные записи")
    def cancel_bookings(self, request, queryset):
        updated = queryset.filter(
            status__in=[Booking.Status.PENDING, Booking.Status.CONFIRMED]
        ).update(status=Booking.Status.CANCELLED)
        self.message_user(request, f"Отменено записей: {updated}.", messages.SUCCESS)

    @admin.action(description="Отметить выполненными")
    def complete_bookings(self, request, queryset):
        updated = queryset.filter(status=Booking.Status.CONFIRMED).update(
            status=Booking.Status.DONE
        )
        self.message_user(request, f"Отмечено выполненными: {updated}.", messages.SUCCESS)
