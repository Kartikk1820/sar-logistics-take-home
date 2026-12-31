"""Business thresholds and paths in one place, so a rule change is a one-line edit."""
from decimal import Decimal
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_FILE = DATA_DIR / "raw" / "shipments.xlsx"
REFERENCE_DIR = DATA_DIR / "reference"

# The data covers jobs booked in this window (used to resolve ambiguous dates).
BOOKING_WINDOW = ("2026-09-01", "2026-11-30")

# Exceptions
OVERDUE_DAYS = 60            # invoice unpaid for more than this many days
STALE_BOOKED_DAYS = 45       # still "Booked" this long after booking -> watch list
STALE_IN_TRANSIT_DAYS = 75   # still "In transit" this long after booking -> watch list

# 10x entry-error detection. A row is treated as a decimal-shift error only when
# its margin is implausible AND dividing the suspect field by 10 lands the margin
# inside the plausible band. Typical jobs run at 6%-25% GP (5th-95th percentile).
SUSPECT_HIGH_MARGIN = Decimal("0.60")    # GP% above this -> revenue may be 10x
SUSPECT_LOW_MARGIN = Decimal("-1.00")    # GP% below this -> cost may be 10x
PLAUSIBLE_MARGIN = (Decimal("-0.30"), Decimal("0.40"))

# Month filter uses booking month (every job has one; ~250 have no invoice).
MONTH_BASIS = "booking"
