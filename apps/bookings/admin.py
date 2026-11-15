from django.contrib import admin

from .models import WorkSchedule, DayOff, Booking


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
