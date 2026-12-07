from django.contrib import admin
from .models import Attendance, Meeting


class AttendanceInline(admin.TabularInline):
    model = Attendance
    extra = 0
    readonly_fields = ("first_joined", "last_seen", "seconds", "is_online")


@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ("title", "scheduled_at", "status", "created_by")
    filter_horizontal = ("invitees",)
    inlines = [AttendanceInline]
