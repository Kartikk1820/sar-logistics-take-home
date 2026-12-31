from django.db import models


class Job(models.Model):
    """One cleaned freight job. All money fields ending in _inr are in rupees."""

    job_no = models.CharField(max_length=20, primary_key=True)
    source_row = models.PositiveIntegerField(help_text="Row number in the source spreadsheet")
    booking_date = models.DateField(db_index=True)
    booking_month = models.CharField(max_length=7, db_index=True)  # YYYY-MM
    branch = models.CharField(max_length=40, db_index=True)
    zone = models.CharField(max_length=10, db_index=True)
    salesperson = models.CharField(max_length=60, db_index=True)
    customer = models.CharField(max_length=120)
    mode = models.CharField(max_length=10, db_index=True)
    direction = models.CharField(max_length=10, db_index=True)
    origin = models.CharField(max_length=10)
    destination = models.CharField(max_length=10)
    status = models.CharField(max_length=20)

    currency = models.CharField(max_length=3)
    fx_rate = models.DecimalField(max_digits=12, decimal_places=6)
    revenue_orig = models.DecimalField(max_digits=16, decimal_places=2)
    cost_orig = models.DecimalField(max_digits=16, decimal_places=2)
    revenue_inr = models.DecimalField(max_digits=16, decimal_places=2)
    cost_inr = models.DecimalField(max_digits=16, decimal_places=2)
    gp_inr = models.DecimalField(max_digits=16, decimal_places=2)

    invoice_date = models.DateField(null=True, blank=True)
    payment_date = models.DateField(null=True, blank=True)

    is_cancelled = models.BooleanField(default=False, db_index=True)
    amount_corrected = models.BooleanField(default=False)
    dq_status = models.CharField(max_length=10, default="clean", db_index=True,
                                 help_text="clean / fixed / ask / not_ours: hardest data-quality tier on this job")
    days_to_pay = models.IntegerField(null=True, blank=True)        # paid invoices only
    days_outstanding = models.IntegerField(null=True, blank=True)   # open invoices, as of snapshot
    booking_age_days = models.IntegerField()

    raw = models.JSONField(default=dict, help_text="Raw cell values as they appeared in the sheet")

    class Meta:
        ordering = ["job_no"]

    def __str__(self):
        return self.job_no


class DataIssue(models.Model):
    rule = models.CharField(max_length=40, db_index=True)
    job_no = models.CharField(max_length=20, db_index=True, blank=True)
    source_row = models.PositiveIntegerField(null=True, blank=True)
    branch = models.CharField(max_length=40, blank=True, db_index=True)
    field = models.CharField(max_length=40, blank=True)
    raw_value = models.CharField(max_length=200, blank=True)
    clean_value = models.CharField(max_length=200, blank=True)
    note = models.CharField(max_length=300, blank=True)
    confidence = models.CharField(max_length=10, default="high")

    class Meta:
        ordering = ["rule", "job_no"]


class PipelineRun(models.Model):
    """Summary of the latest load: waterfall, counts, as-of date, FX used."""

    created_at = models.DateTimeField(auto_now_add=True)
    source_file = models.CharField(max_length=200)
    summary = models.JSONField(default=dict)

    class Meta:
        get_latest_by = "created_at"
