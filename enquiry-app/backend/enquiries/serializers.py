import re
from decimal import Decimal

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from .models import Enquiry, EnquiryEvent

CODE_FORMAT = {"Air": re.compile(r"^[A-Z]{3}$"), "Sea": re.compile(r"^[A-Z]{5}$")}
UNITS_BY_MODE = {"Air": {"kg"}, "Sea": {"cbm", "teu"}}

def today():
    return timezone.localdate()  # Asia/Kolkata, not the server's UTC date


class EnquiryEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnquiryEvent
        fields = ["from_stage", "to_stage", "note", "created_at"]


class EnquirySerializer(serializers.ModelSerializer):
    events = EnquiryEventSerializer(many=True, read_only=True)
    days_overdue = serializers.SerializerMethodField()
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = Enquiry
        fields = [
            "id", "owner_name", "branch", "customer_name", "contact_name", "contact_phone", "contact_email",
            "mode", "direction", "origin", "destination", "volume_value", "volume_unit", "stage",
            "follow_up_date", "quoted_amount_inr", "lost_reason", "notes", "created_at", "updated_at",
            "closed_at", "events", "days_overdue",
        ]
        read_only_fields = ["id", "owner_name", "branch", "stage", "lost_reason", "created_at", "updated_at", "closed_at", "events"]

    def get_days_overdue(self, obj) -> int | None:
        if obj.stage not in Enquiry.OPEN_STAGES:
            return None
        return (today() - obj.follow_up_date).days

    def get_owner_name(self, obj) -> str:
        return obj.owner.get_full_name() or obj.owner.username

    def validate(self, attrs):
        inst = self.instance
        get = lambda k: attrs.get(k, getattr(inst, k, None) if inst else None)  # noqa: E731
        errors = {}

        for k in ("customer_name", "contact_name", "notes", "contact_phone"):
            if k in attrs and isinstance(attrs[k], str):
                attrs[k] = " ".join(attrs[k].split()) if k != "notes" else attrs[k].strip()

        mode = get("mode")
        for k in ("origin", "destination"):
            if k in attrs:
                attrs[k] = attrs[k].strip().upper()
            code = attrs.get(k, get(k))
            if mode and code and not CODE_FORMAT[mode].match(code):
                errors[k] = ("Use a 3-letter IATA airport code, e.g. BOM" if mode == "Air"
                             else "Use a 5-letter UN/LOCODE port code, e.g. INNSA")
        if get("origin") and get("origin") == get("destination"):
            errors["destination"] = "Destination must differ from origin."

        unit = get("volume_unit")
        if mode and unit and unit not in UNITS_BY_MODE[mode]:
            errors["volume_unit"] = "Air volume is in kg; sea volume is in CBM (LCL) or TEU (FCL)."

        if not inst or "contact_phone" in attrs or "contact_email" in attrs:
            if not (get("contact_phone") or get("contact_email")):
                errors["contact_phone"] = "Give a phone number or an email for the contact."

        if "follow_up_date" in attrs and attrs["follow_up_date"] < today():
            errors["follow_up_date"] = "Follow-up date cannot be in the past."

        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def create(self, validated):
        user = self.context["request"].user
        # The owner is the signed-in user. It is never read from the request body.
        if Enquiry.objects.filter(owner=user).count() >= settings.MAX_ENQUIRIES_PER_USER:
            raise serializers.ValidationError({"non_field_errors": ["Demo limit reached for this account."]})
        validated["owner"] = user
        validated["branch"] = getattr(getattr(user, "profile", None), "branch", "")
        enquiry = super().create(validated)
        EnquiryEvent.objects.create(enquiry=enquiry, from_stage="", to_stage=enquiry.stage, note="Enquiry logged", by=user)
        return enquiry


class TransitionSerializer(serializers.Serializer):
    """Stage changes go through one place so the rules are enforced server-side."""

    ALLOWED = {
        "New": {"Quoted", "Lost"},
        "Quoted": {"Won", "Lost"},
        "Won": {"Quoted"},   # reopen
        "Lost": {"Quoted"},  # reopen
    }

    to_stage = serializers.ChoiceField(choices=Enquiry.Stage.choices)
    follow_up_date = serializers.DateField(required=False)
    quoted_amount_inr = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, min_value=Decimal("0"))
    lost_reason = serializers.ChoiceField(choices=Enquiry.LostReason.choices, required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)

    def validate(self, attrs):
        enquiry: Enquiry = self.context["enquiry"]
        to = attrs["to_stage"]
        if to not in self.ALLOWED[enquiry.stage]:
            raise serializers.ValidationError(
                {"to_stage": f"Cannot move from {enquiry.stage} to {to}. Allowed: {', '.join(sorted(self.ALLOWED[enquiry.stage]))}."})
        if to == "Quoted":
            fu = attrs.get("follow_up_date")
            if not fu:
                raise serializers.ValidationError({"follow_up_date": "Set the date to chase this quote."})
            if fu < today():
                raise serializers.ValidationError({"follow_up_date": "Follow-up date cannot be in the past."})
        if to == "Lost" and not attrs.get("lost_reason"):
            raise serializers.ValidationError({"lost_reason": "Pick why it was lost. Sales leadership tracks this."})
        return attrs

    def save(self):
        enquiry: Enquiry = self.context["enquiry"]
        d = self.validated_data
        before = enquiry.stage
        enquiry.stage = d["to_stage"]
        if d["to_stage"] == "Quoted":
            enquiry.follow_up_date = d["follow_up_date"]
            if d.get("quoted_amount_inr") is not None:
                enquiry.quoted_amount_inr = d["quoted_amount_inr"]
            enquiry.closed_at = None
            enquiry.lost_reason = ""
        elif d["to_stage"] in ("Won", "Lost"):
            enquiry.closed_at = timezone.now()
            enquiry.lost_reason = d.get("lost_reason", "") if d["to_stage"] == "Lost" else ""
        enquiry.save()
        note = d.get("note") or (f"Lost: {enquiry.lost_reason}" if enquiry.stage == "Lost" else "")
        EnquiryEvent.objects.create(enquiry=enquiry, from_stage=before, to_stage=enquiry.stage, note=note,
                                    by=self.context["request"].user)
        return enquiry
