from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Enquiry(models.Model):
    class Stage(models.TextChoices):
        NEW = "New"
        QUOTED = "Quoted"
        WON = "Won"
        LOST = "Lost"

    class Mode(models.TextChoices):
        AIR = "Air"
        SEA = "Sea"

    class Direction(models.TextChoices):
        EXPORT = "Export"
        IMPORT = "Import"

    class VolumeUnit(models.TextChoices):
        KG = "kg", "kg (chargeable weight)"
        CBM = "cbm", "CBM (LCL)"
        TEU = "teu", "TEU (FCL)"

    class LostReason(models.TextChoices):
        PRICE = "Price"
        TRANSIT = "Transit time"
        SPACE = "No space / equipment"
        POSTPONED = "Customer postponed"
        COMPETITOR = "Went with incumbent"
        OTHER = "Other"

    OPEN_STAGES = (Stage.NEW, Stage.QUOTED)

    # Who owns it. Always set by the server from the login session, never from the request body.
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="enquiries")
    branch = models.CharField(max_length=40, blank=True)

    customer_name = models.CharField(max_length=120)
    contact_name = models.CharField(max_length=80)
    contact_phone = models.CharField(max_length=20, blank=True)
    contact_email = models.EmailField(blank=True)

    mode = models.CharField(max_length=3, choices=Mode.choices)
    direction = models.CharField(max_length=6, choices=Direction.choices, blank=True)
    origin = models.CharField(max_length=5)
    destination = models.CharField(max_length=5)
    volume_value = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    volume_unit = models.CharField(max_length=3, choices=VolumeUnit.choices)

    stage = models.CharField(max_length=6, choices=Stage.choices, default=Stage.NEW, db_index=True)
    follow_up_date = models.DateField(db_index=True)
    quoted_amount_inr = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    lost_reason = models.CharField(max_length=30, choices=LostReason.choices, blank=True)
    notes = models.TextField(blank=True, max_length=2000)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["follow_up_date", "-created_at"]
        verbose_name_plural = "enquiries"
        indexes = [models.Index(fields=["owner", "stage", "follow_up_date"])]

    def __str__(self):
        return f"{self.customer_name} {self.origin}->{self.destination} ({self.stage})"

    @property
    def is_open(self) -> bool:
        return self.stage in self.OPEN_STAGES


class EnquiryEvent(models.Model):
    """Audit trail of stage changes (who moved what, when). Basis for funnel metrics later."""

    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name="events")
    from_stage = models.CharField(max_length=6, blank=True)
    to_stage = models.CharField(max_length=6)
    note = models.CharField(max_length=300, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
