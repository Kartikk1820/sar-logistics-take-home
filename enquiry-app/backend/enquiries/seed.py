"""Demo accounts and demo enquiries. Enquiry dates are relative to today, so the
follow-up lists always show something overdue, something due today and something upcoming."""
import json
import os
import secrets
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile

from .models import Enquiry, EnquiryEvent

HEAD_USERNAME = "sales.head"

# (owner, customer, contact, phone, mode, direction, origin, dest, volume, unit, stage, follow-up offset days, quote, lost reason, note)
DEMO = [
    ("Rahul Sharma", "Saffron Pharma Pvt Ltd", "Anita Rao", "9820011122", "Air", "Export", "BOM", "JFK", 850, "kg", "Quoted", -3, 412000, "", "Temperature-controlled, 2-8°C. Customer comparing with incumbent."),
    ("Rahul Sharma", "Kaveri Garments Pvt Ltd", "Suresh Pillai", "9821133344", "Sea", "Export", "INNSA", "GBFXT", 2, "teu", "New", 0, None, "", "Monthly volume possible if first shipment goes well."),
    ("Priya Nair", "Orient Chemicals Pvt Ltd", "Farah Khan", "9833344455", "Sea", "Import", "AEJEA", "INNSA", 1, "teu", "Quoted", -1, 186000, "", "ISO tank enquiry; asked for DG documentation."),
    ("Priya Nair", "Apex Steel Pvt Ltd", "Vivek Jain", "9819922233", "Sea", "Export", "INNSA", "DEHAM", 18, "cbm", "New", 2, None, "", ""),
    ("Sneha Iyer", "Global Auto Parts Pvt Ltd", "Rakesh Kulkarni", "9890012345", "Air", "Import", "FRA", "BOM", 1200, "kg", "New", -5, None, "", "Urgent spare parts, AOG-style timelines."),
    ("Vikas Gupta", "Shree Garments Pvt Ltd", "Hetal Shah", "9879011122", "Sea", "Export", "INMUN", "USNYC", 4, "teu", "Quoted", 0, 925000, "", "Wants transit time under 35 days."),
    ("Vikas Gupta", "Lotus Foods Pvt Ltd", "Manoj Patel", "9879022233", "Sea", "Export", "INMUN", "AEJEA", 2, "teu", "Won", 6, 210000, "", "First shipment booked."),
    ("Meera Pillai", "Coastal Spices Pvt Ltd", "Lakshmi Iyer", "9840011223", "Sea", "Export", "INMAA", "SGSIN", 12, "cbm", "Lost", 3, 98000, "Price", "Lost to a lower rate by Rs 6,000."),
    ("Nikhil Malhotra", "Pioneer Steel Pvt Ltd", "Bijay Das", "9437011122", "Sea", "Export", "INVTZ", "CNSHA", 6, "teu", "New", 5, None, "", ""),
    ("Arjun Singh", "Monarch Electronics Pvt Ltd", "Neeraj Arora", "9811012345", "Air", "Import", "PVG", "DEL", 640, "kg", "Quoted", 1, 288000, "", ""),
    ("Karan Mehta", "Bluewave Pharma Pvt Ltd", "Deepa Menon", "9840099887", "Air", "Export", "MAA", "LHR", 300, "kg", "New", -2, None, "", "Needs GDP-compliant handling."),
    ("Anjali Bose", "Nova Engineering Pvt Ltd", "Rohit Saini", "9829012345", "Sea", "Import", "NLRTM", "INNSA", 1, "teu", "Quoted", 4, 154000, "", ""),
]



def roster() -> list[dict]:
    return json.loads((settings.DATA_DIR / "salespeople.json").read_text())["roster"]


def username_for(name: str) -> str:
    return name.lower().replace(" ", ".")


def demo_password() -> tuple[str, bool]:
    """DEMO_PASSWORD from the environment. Locally (DEBUG) there is a documented default;
    in production we refuse to invent a guessable one and generate a random one instead."""
    pw = os.environ.get("DEMO_PASSWORD")
    if pw:
        return pw, False
    if settings.DEBUG:
        return "demo-local-only", False
    return secrets.token_urlsafe(12), True


@transaction.atomic
def seed_users(reset_passwords: bool = False) -> tuple[int, str | None]:
    """One account per salesperson, plus a sales head who can see everyone's enquiries.
    Returns (accounts created, generated password if one had to be invented)."""
    User = get_user_model()
    password, generated, used = None, False, False
    created = 0
    people = [(p["name"], p["branch"], False) for p in roster()] + [("Sales Head", "", True)]
    for name, branch, is_head in people:
        username = HEAD_USERNAME if is_head else username_for(name)
        first, _, last = name.partition(" ")
        user, was_created = User.objects.get_or_create(username=username, defaults={
            "first_name": first, "last_name": last, "is_staff": is_head})
        if was_created or reset_passwords:
            if password is None:
                password, generated = demo_password()
            used = True
            user.set_password(password)
            user.save()
        Profile.objects.update_or_create(user=user, defaults={"branch": branch})
        created += was_created
    return created, (password if generated and used else None)


@transaction.atomic
def seed_enquiries(reset: bool = True) -> int:
    if reset:
        Enquiry.objects.all().delete()
    User = get_user_model()
    today = timezone.localdate()
    for (owner, cust, contact, phone, mode, direction, o, d, vol, unit, stage, offset, quote, lost, note) in DEMO:
        user = User.objects.get(username=username_for(owner))
        e = Enquiry.objects.create(
            owner=user, branch=user.profile.branch, customer_name=cust, contact_name=contact,
            contact_phone=phone, mode=mode, direction=direction, origin=o, destination=d,
            volume_value=Decimal(vol), volume_unit=unit, stage=stage,
            follow_up_date=today + timedelta(days=offset),
            quoted_amount_inr=Decimal(quote) if quote else None, lost_reason=lost, notes=note,
            closed_at=timezone.now() if stage in ("Won", "Lost") else None,
        )
        EnquiryEvent.objects.create(enquiry=e, from_stage="", to_stage="New", note="Enquiry logged", by=user)
        if stage != "New":
            EnquiryEvent.objects.create(enquiry=e, from_stage="New", to_stage="Quoted", note="Quote sent", by=user)
        if stage in ("Won", "Lost"):
            EnquiryEvent.objects.create(enquiry=e, from_stage="Quoted", to_stage=stage, note=lost or "", by=user)
    return len(DEMO)
