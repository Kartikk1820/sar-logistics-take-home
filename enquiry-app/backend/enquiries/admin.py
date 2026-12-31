from django.contrib import admin

from .models import Enquiry, EnquiryEvent


class EventInline(admin.TabularInline):
    model = EnquiryEvent
    extra = 0
    readonly_fields = ["from_stage", "to_stage", "note", "by", "created_at"]


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    list_display = ["customer_name", "owner", "mode", "origin", "destination", "stage", "follow_up_date"]
    list_filter = ["stage", "mode", "owner"]
    search_fields = ["customer_name", "contact_name"]
    inlines = [EventInline]
