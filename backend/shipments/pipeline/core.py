"""Cleaning pipeline: raw branch spreadsheet -> clean jobs + issue log + summary.

Pure Python, no database, so it can be unit-tested directly and reused later to
validate a branch's weekly upload. Steps run in a fixed order and the money
totals are snapshotted after each financial step, which gives the
before/after waterfall for free and guarantees it reconciles.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl

from .. import config
from ..formatting import inr
from .dates import candidates, describe_raw, in_range
from .rules import RULES, TIER_ORDER

EXPECTED_COLUMNS = [
    "job_no", "booking_date", "branch", "zone", "salesperson", "customer", "mode", "direction",
    "origin", "destination", "revenue", "cost", "currency", "invoice_date", "payment_date", "status",
]
ALLOWED = {
    "mode": {"Air", "Sea"},
    "direction": {"Import", "Export"},
    "status": {"Booked", "In transit", "Delivered", "Cancelled"},
    "currency": {"INR", "USD", "AED"},
}
PAISE = Decimal("0.01")
ZERO = Decimal("0")


@dataclass
class PipelineResult:
    jobs: list[dict]
    issues: list[dict]
    summary: dict
    raw_rows: dict = field(default_factory=dict)  # job_no -> raw cell values (for the job drawer)


# --------------------------------------------------------------------------- helpers

def _money(v) -> Decimal:
    if v is None or v == "":
        return ZERO
    return Decimal(str(v))


def _norm_key(s: str) -> str:
    return " ".join(str(s).lower().split())


def _fmt_inr(d: Decimal) -> str:
    return inr(d)


def load_reference(ref_dir: Path = config.REFERENCE_DIR) -> dict:
    branches = json.loads((ref_dir / "branches.json").read_text())["branches"]
    sales = json.loads((ref_dir / "salespeople.json").read_text())
    fx = json.loads((ref_dir / "fx_rates.json").read_text())
    return {"branches": branches, "sales": sales, "fx": fx}


def read_rows(path: Path) -> list[dict]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else "" for h in next(it)]
    missing = [c for c in EXPECTED_COLUMNS if c not in header]
    if missing:
        raise ValueError(f"Missing columns in {path.name}: {missing}")
    idx = {c: header.index(c) for c in EXPECTED_COLUMNS}
    rows = []
    for n, values in enumerate(it, start=2):
        if values is None or all(v is None for v in values):
            continue
        row = {c: values[idx[c]] for c in EXPECTED_COLUMNS}
        row["_row"] = n
        rows.append(row)
    wb.close()
    return rows


def _totals(jobs: list[dict], rev_key: str, cost_key: str, label: str, step: str, note: str) -> dict:
    rev = sum((j[rev_key] for j in jobs), ZERO)
    cost = sum((j[cost_key] for j in jobs), ZERO)
    gp = rev - cost
    return {
        "step": step, "label": label, "note": note, "rows": len(jobs),
        "revenue": float(rev.quantize(PAISE)), "cost": float(cost.quantize(PAISE)),
        "gp": float(gp.quantize(PAISE)), "gp_pct": float(gp / rev * 100) if rev else 0.0,
    }


# --------------------------------------------------------------------------- pipeline

def run_pipeline(path: Path = config.RAW_FILE, reference: dict | None = None) -> PipelineResult:
    ref = reference or load_reference()
    issues: list[dict] = []

    def log(rule, job, field_="", raw="", clean="", note="", confidence="high"):
        issues.append({
            "rule": rule, "job_no": job.get("job_no", ""), "source_row": job.get("_row"),
            "branch": job.get("branch", ""), "field": field_, "raw_value": str(raw),
            "clean_value": str(clean), "note": note, "confidence": confidence,
        })

    rows = read_rows(path)
    waterfall = []

    # Raw totals, exactly as someone summing the sheet in Excel would get them.
    for r in rows:
        r["_rev_raw"], r["_cost_raw"] = _money(r["revenue"]), _money(r["cost"])
    waterfall.append(_totals(rows, "_rev_raw", "_cost_raw", "Raw sheet, summed as-is", "raw",
                             "All rows, every currency added together as if it were rupees."))

    # 1. Duplicates ---------------------------------------------------------
    seen_full: dict[tuple, int] = {}
    seen_job: dict[str, dict] = {}
    jobs: list[dict] = []
    for r in rows:
        key = tuple(r[c] for c in EXPECTED_COLUMNS)
        job_no = str(r["job_no"]).strip()
        r["job_no"] = job_no
        if key in seen_full:
            log("DUPLICATE_ROW", r, "job_no", job_no, "removed", f"Identical to row {seen_full[key]}")
            continue
        if job_no in seen_job:
            log("JOB_NO_CONFLICT", r, "job_no", job_no, "removed",
                f"Differs from row {seen_job[job_no]['_row']}; first row kept")
            continue
        seen_full[key] = r["_row"]
        seen_job[job_no] = r
        jobs.append(r)
    raw_rows = {j["job_no"]: {c: describe_raw(j[c]) for c in EXPECTED_COLUMNS} for j in jobs}
    win_lo, win_hi = (date.fromisoformat(d) for d in config.BOOKING_WINDOW)
    # Naive-read impact: what you get if Excel's date cells are trusted as-is.
    # Computed now, before any cell is corrected.
    naive = _naive_date_impact(jobs, win_lo, win_hi)
    waterfall.append(_totals(jobs, "_rev_raw", "_cost_raw", "Remove duplicate rows", "dedupe",
                             f"{len(rows) - len(jobs)} duplicate rows dropped."))

    # 2. Text fields: trim, validate allowed values ----------------------------
    for j in jobs:
        j["_raw_salesperson"] = str(j["salesperson"] or "")
        for c in ("branch", "zone", "salesperson", "customer", "mode", "direction",
                  "origin", "destination", "currency", "status"):
            j[c] = " ".join(str(j[c]).split()) if j[c] is not None else ""
        for c, allowed in ALLOWED.items():
            if j[c] not in allowed:
                log("INVALID_VALUE", j, c, j[c], j[c], f"Expected one of {sorted(allowed)}")

    # 3. Salesperson names -> roster ----------------------------------------
    roster = {_norm_key(p["name"]): p["name"] for p in ref["sales"]["roster"]}
    aliases = {_norm_key(k): v for k, v in ref["sales"]["aliases"].items()}
    for j in jobs:
        raw_name = j["_raw_salesperson"]
        key = _norm_key(j["salesperson"])
        canonical = roster.get(key) or aliases.get(key)
        if canonical:
            if raw_name != canonical:
                log("SALESPERSON_ALIAS", j, "salesperson", repr(raw_name), canonical)
            j["salesperson"] = canonical
        else:
            log("UNKNOWN_SALESPERSON", j, "salesperson", raw_name, raw_name)

    # 4. Zone from branch master --------------------------------------------
    for j in jobs:
        master_zone = ref["branches"].get(j["branch"])
        if master_zone is None:
            log("UNKNOWN_BRANCH", j, "branch", j["branch"], j["branch"])
        elif j["zone"] != master_zone:
            log("ZONE_MISMATCH", j, "zone", j["zone"], master_zone, f"{j['branch']} belongs to {master_zone}")
            j["zone"] = master_zone

    # 5. Dates -----------------------------------------------------------------
    later_hi = win_hi + timedelta(days=150)  # invoices/payments can trail bookings

    def resolve_later(j, col):
        c = candidates(j[col])
        if not c.swappable:
            return c.as_is
        a_ok, s_ok = in_range(c.as_is, win_lo, later_hi), in_range(c.swapped, win_lo, later_hi)
        chosen = c.swapped if (s_ok or not a_ok) else c.as_is
        if chosen == c.swapped:
            log("DATE_DAY_MONTH_SWAPPED", j, col, describe_raw(j[col]), chosen.isoformat())
        if not (a_ok or s_ok):
            log("DATE_OUT_OF_RANGE", j, col, describe_raw(j[col]), chosen.isoformat())
        return chosen

    for j in jobs:
        j["invoice_date"] = resolve_later(j, "invoice_date")
        j["payment_date"] = resolve_later(j, "payment_date")

        c = candidates(j["booking_date"])
        if c.kind == "blank":
            raise ValueError(f"{j['job_no']}: booking_date is blank")
        if not c.swappable:
            chosen = c.as_is
            if not in_range(chosen, win_lo, win_hi):
                log("DATE_OUT_OF_RANGE", j, "booking_date", describe_raw(j["booking_date"]), chosen.isoformat())
        else:
            a_ok, s_ok = in_range(c.as_is, win_lo, win_hi), in_range(c.swapped, win_lo, win_hi)
            inv = j["invoice_date"]
            if s_ok and not a_ok:
                chosen = c.swapped
            elif a_ok and not s_ok:
                chosen = c.as_is
            elif a_ok and s_ok:
                if inv is not None and c.swapped > inv and c.as_is <= inv:
                    chosen, why = c.as_is, "swapped reading would fall after the invoice date"
                else:
                    chosen, why = c.swapped, "dominant pattern (swapped)"
                log("DATE_AMBIGUOUS", j, "booking_date", describe_raw(j["booking_date"]), chosen.isoformat(),
                    f"Could be {c.as_is:%d %b} or {c.swapped:%d %b}; chose {chosen:%d %b}: {why}", "low")
            else:
                chosen = c.swapped
                log("DATE_OUT_OF_RANGE", j, "booking_date", describe_raw(j["booking_date"]), chosen.isoformat())
            if chosen == c.swapped:
                log("DATE_DAY_MONTH_SWAPPED", j, "booking_date", describe_raw(j["booking_date"]), chosen.isoformat())
        j["booking_date"] = chosen

    # 6. Currency -> INR ------------------------------------------------------------
    fx = ref["fx"]
    peg = Decimal(fx["aed_per_usd_peg"])
    for j in jobs:
        month = j["booking_date"].strftime("%Y-%m")
        j["booking_month"] = month
        j["revenue_orig"], j["cost_orig"] = j["_rev_raw"], j["_cost_raw"]
        cur = j["currency"]
        if cur == "INR":
            rate = Decimal("1")
        else:
            if month not in fx["usd_inr"]:
                raise ValueError(f"No FX rate for {month} (job {j['job_no']})")
            usd = Decimal(fx["usd_inr"][month])
            if cur == "USD":
                rate = usd
            elif cur == "AED":
                rate = (usd / peg).quantize(Decimal("0.000001"), ROUND_HALF_UP)
            else:
                raise ValueError(f"Unsupported currency {cur!r} (job {j['job_no']})")
        j["fx_rate"] = rate
        j["revenue_inr"] = (j["revenue_orig"] * rate).quantize(PAISE, ROUND_HALF_UP)
        j["cost_inr"] = (j["cost_orig"] * rate).quantize(PAISE, ROUND_HALF_UP)
        if cur != "INR":
            log("FOREIGN_CURRENCY", j, "revenue / cost",
                f"{cur} {j['revenue_orig']:,.2f} / {j['cost_orig']:,.2f}",
                f"{_fmt_inr(j['revenue_inr'])} / {_fmt_inr(j['cost_inr'])}",
                f"@ {rate} INR per {cur} ({month} average)")
    waterfall.append(_totals(jobs, "revenue_inr", "cost_inr", "Convert USD and AED to INR", "fx",
                             "Monthly average rate for the booking month; AED via the USD peg."))

    # 7. 10x entry errors -------------------------------------------------------
    lo_band, hi_band = config.PLAUSIBLE_MARGIN
    for j in jobs:
        j["amount_corrected"] = False
        rev, cost = j["revenue_orig"], j["cost_orig"]
        if rev <= 0 or cost <= 0:
            continue
        margin = (rev - cost) / rev
        fixed_field = None
        if margin > config.SUSPECT_HIGH_MARGIN:
            m2 = (rev / 10 - cost) / (rev / 10)
            if lo_band <= m2 <= hi_band:
                fixed_field, new_rev, new_cost = "revenue", rev / 10, cost
        elif margin < config.SUSPECT_LOW_MARGIN:
            m2 = (rev - cost / 10) / rev
            if lo_band <= m2 <= hi_band:
                fixed_field, new_rev, new_cost = "cost", rev, cost / 10
        else:
            continue
        if fixed_field is None:
            log("IMPLAUSIBLE_MARGIN", j, "revenue / cost", f"{inr(rev)} / {inr(cost)}", "unchanged",
                f"GP% {margin * 100:.0f}% and a 10x correction does not explain it")
            continue
        old = rev if fixed_field == "revenue" else cost
        new = new_rev if fixed_field == "revenue" else new_cost
        log("AMOUNT_10X", j, fixed_field, inr(old), inr(new),
            f"GP% {margin * 100:.0f}% -> {m2 * 100:.1f}% after correction; confirm with branch")
        j["revenue_orig"], j["cost_orig"] = new_rev, new_cost
        j["revenue_inr"] = (new_rev * j["fx_rate"]).quantize(PAISE, ROUND_HALF_UP)
        j["cost_inr"] = (new_cost * j["fx_rate"]).quantize(PAISE, ROUND_HALF_UP)
        j["amount_corrected"] = True
    waterfall.append(_totals(jobs, "revenue_inr", "cost_inr", "Correct 10x entry errors", "decimal_shift",
                             "Extra-zero typos divided by 10 where the evidence is unambiguous."))

    # 8. Cancelled jobs -----------------------------------------------------------
    for j in jobs:
        j["is_cancelled"] = j["status"] == "Cancelled"
        if j["is_cancelled"] and (j["revenue_orig"] > 0 or j["cost_orig"] > 0):
            log("CANCELLED_WITH_AMOUNT", j, "revenue / cost",
                f"{_fmt_inr(j['revenue_inr'])} / {_fmt_inr(j['cost_inr'])}", "excluded from KPIs")
    live = [j for j in jobs if not j["is_cancelled"]]
    waterfall.append(_totals(live, "revenue_inr", "cost_inr", "Exclude cancelled jobs", "cancelled",
                             f"{len(jobs) - len(live)} cancelled jobs reported separately."))

    # 9. Timeline flags and derived fields -------------------------------------------
    all_dates = [d for j in jobs for d in (j["booking_date"], j["invoice_date"], j["payment_date"]) if d]
    as_of = max(all_dates)
    for j in jobs:
        inv, pay, bk = j["invoice_date"], j["payment_date"], j["booking_date"]
        if inv and inv < bk:
            log("INVOICE_BEFORE_BOOKING", j, "invoice_date", f"booked {bk:%d %b}", f"invoiced {inv:%d %b}",
                f"Invoice {(bk - inv).days} days before booking")
        if pay and inv and pay < inv:
            log("PAYMENT_BEFORE_INVOICE", j, "payment_date", f"invoiced {inv:%d %b}", f"paid {pay:%d %b}")
        if pay and inv is None:
            log("PAYMENT_WITHOUT_INVOICE", j, "invoice_date", "(blank)", f"paid {pay:%d %b}",
                "Payment recorded, invoice date missing")
        if j["status"] == "Delivered" and inv is None:
            log("DELIVERED_NOT_INVOICED", j, "invoice_date", "(blank)", "(blank)",
                f"Unbilled {_fmt_inr(j['revenue_inr'])}")
        j["gp_inr"] = j["revenue_inr"] - j["cost_inr"]
        j["days_to_pay"] = (pay - inv).days if (pay and inv and pay >= inv) else None
        j["days_outstanding"] = (as_of - inv).days if (inv and not pay) else None
        j["booking_age_days"] = (as_of - bk).days


    # 10. Four-way verdict per job: the hardest tier of any issue on it ---------------
    rank = {t: n for n, t in enumerate(TIER_ORDER)}
    verdict = {}
    for i in issues:
        t = RULES[i["rule"]]["tier"]
        if rank[t] > rank[verdict.get(i["job_no"], "clean")]:
            verdict[i["job_no"]] = t
    for j in jobs:
        j["dq_status"] = verdict.get(j["job_no"], "clean")
    tier_counts = Counter(j["dq_status"] for j in jobs)

    clean_paid = [j["days_to_pay"] for j in live if j["days_to_pay"] is not None]
    rule_counts = Counter(i["rule"] for i in issues)
    before, after = waterfall[0], waterfall[-1]
    summary = {
        "source_file": Path(path).name,
        "rows_read": len(rows),
        "unique_jobs": len(jobs),
        "live_jobs": len(live),
        "cancelled_jobs": len(jobs) - len(live),
        "as_of": as_of.isoformat(),
        "booking_window": list(config.BOOKING_WINDOW),
        "fx": {"source": fx["source"], "source_url": fx["source_url"], "retrieved": fx["retrieved"],
               "usd_inr": fx["usd_inr"], "aed_per_usd_peg": fx["aed_per_usd_peg"]},
        "waterfall": waterfall,
        "before_after": {"before": before, "after": after},
        "date_impact": {**naive, "clean_avg_days_to_pay": round(sum(clean_paid) / len(clean_paid), 1) if clean_paid else None},
        "rule_counts": dict(rule_counts),
        "tier_counts": {t: tier_counts.get(t, 0) for t in TIER_ORDER},
        "jobs_with_issues": len({i["job_no"] for i in issues if i["rule"] not in ("DUPLICATE_ROW", "JOB_NO_CONFLICT")}),
    }

    for j in jobs:
        j["source_row"] = j["_row"]
        for k in [k for k in j if k.startswith("_")]:
            j.pop(k)
        for k in ("revenue", "cost"):
            j.pop(k, None)
    return PipelineResult(jobs=jobs, issues=issues, summary=summary, raw_rows=raw_rows)


def _naive_date_impact(unique, win_lo, win_hi) -> dict:
    """Read each unique row the 'obvious' way: Excel date cells as-is, text day-first."""
    outside, durations = 0, []
    months = Counter()
    for r in unique:
        b = candidates(r["booking_date"]).as_is
        months[b.strftime("%Y-%m")] += 1
        if not in_range(b, win_lo, win_hi):
            outside += 1
        inv, pay = candidates(r["invoice_date"]).as_is, candidates(r["payment_date"]).as_is
        if inv and pay and r["status"] != "Cancelled":
            durations.append((pay - inv).days)
    return {
        "naive_distinct_months": len(months),
        "naive_rows_outside_window": outside,
        "naive_avg_days_to_pay": round(sum(durations) / len(durations), 1) if durations else None,
        "naive_negative_durations": sum(1 for d in durations if d < 0),
    }
