"""Independent re-implementation of the cleaning rules in pandas.

Written separately from backend/shipments/pipeline (no shared code, only the
shared reference data). The Django test suite asserts that the app's totals
match the numbers written here to reference_totals.json, so a logic bug in
either implementation shows up as a test failure.

Usage:  python analysis/reference_check.py   (needs pandas + openpyxl)
"""
import json
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "backend" / "data" / "raw" / "shipments.xlsx"
REF = ROOT / "backend" / "data" / "reference"
OUT = Path(__file__).resolve().parent / "reference_totals.json"
WIN = (date(2026, 9, 1), date(2026, 11, 30))

fx = json.loads((REF / "fx_rates.json").read_text())
branches = json.loads((REF / "branches.json").read_text())["branches"]

df = pd.read_excel(RAW, dtype=object)
raw_rev = df.revenue.astype(float).sum()
df = df.drop_duplicates().reset_index(drop=True)


def readings(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None, None
    if isinstance(v, str):
        d, m, y = map(int, v.split("/"))
        x = date(y, m, d)
        return x, x
    v = v.date() if isinstance(v, datetime) else v
    return v, (date(v.year, v.day, v.month) if v.day <= 12 else v)


def later(v):
    a, s = readings(v)
    return s  # invoice/payment cells: always swapped (all fall Sep-Dec)


def booking(v, inv):
    a, s = readings(v)
    if a == s:
        return a
    a_in, s_in = WIN[0] <= a <= WIN[1], WIN[0] <= s <= WIN[1]
    if s_in and not a_in:
        return s
    if a_in and not s_in:
        return a
    if inv is not None and s > inv and a <= inv:
        return a
    return s


df["inv"] = df.invoice_date.map(later)
df["pay"] = df.payment_date.map(later)
df["bk"] = [booking(b, i) for b, i in zip(df.booking_date, df.inv)]
df["month"] = [d.strftime("%Y-%m") for d in df.bk]
df["zone"] = df.branch.map(branches)

usd = df.month.map(lambda m: float(fx["usd_inr"][m]))
df["rate"] = np.select([df.currency == "USD", df.currency == "AED"],
                       [usd, (usd / float(fx["aed_per_usd_peg"])).round(6)], 1.0)
rev, cost = df.revenue.astype(float), df.cost.astype(float)
m = (rev - cost) / rev.replace(0, np.nan)
rev = np.where(m > 0.6, rev / 10, rev)
cost = np.where(m < -1.0, cost / 10, cost)
df["rev_inr"] = (rev * df.rate).round(2)
df["cost_inr"] = (cost * df.rate).round(2)

live = df[df.status != "Cancelled"].copy()
live["gp"] = live.rev_inr - live.cost_inr
paid = live[live.pay.notna() & live.inv.notna()]
days = [(p - i).days for p, i in zip(paid.pay, paid.inv)]
as_of = max(max(df.bk), max(d for d in df.inv if d), max(d for d in df.pay if d))
open_ = live[live.inv.notna() & live.pay.isna()]
overdue = open_[[(as_of - i).days > 60 for i in open_.inv]]

totals = {
    "raw_revenue": round(raw_rev, 2),
    "unique_jobs": int(len(df)),
    "live_jobs": int(len(live)),
    "revenue": round(float(live.rev_inr.sum()), 2),
    "gp": round(float(live.gp.sum()), 2),
    "gp_pct": round(float(live.gp.sum() / live.rev_inr.sum() * 100), 2),
    "avg_days_to_pay": round(sum(days) / len(days), 1),
    "as_of": as_of.isoformat(),
    "overdue_count": int(len(overdue)),
    "overdue_amount": round(float(overdue.rev_inr.sum()), 2),
    "jobs_by_month": live.groupby("month").size().to_dict(),
    "revenue_by_zone": {z: round(float(v), 2) for z, v in live.groupby("zone").rev_inr.sum().items()},
    "negative_margin_jobs": int((live.gp < 0).sum()),
    "delivered_not_invoiced": int(((df.status == "Delivered") & df.inv.isna()).sum()),
}
OUT.write_text(json.dumps(totals, indent=2) + "\n")
print(json.dumps(totals, indent=2))
