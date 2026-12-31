from django.contrib import admin

from .models import DataIssue, Job, PipelineRun


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ["job_no", "booking_date", "branch", "salesperson", "customer", "status", "revenue_inr", "gp_inr"]
    list_filter = ["zone", "branch", "status", "mode", "direction", "currency", "amount_corrected"]
    search_fields = ["job_no", "customer"]


@admin.register(DataIssue)
class DataIssueAdmin(admin.ModelAdmin):
    list_display = ["rule", "job_no", "branch", "field", "raw_value", "clean_value", "confidence"]
    list_filter = ["rule", "branch", "confidence"]
    search_fields = ["job_no"]


admin.site.register(PipelineRun)
