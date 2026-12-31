"""Metric definitions and aggregations behind every number on the dashboard.

Definitions (also shown on the Definitions page):
  Revenue      sum of revenue_inr over non-cancelled jobs
  Gross profit revenue - cost over non-cancelled jobs
  GP %         gross profit / revenue (weighted, not an average of job margins)
  Jobs         count of non-cancelled jobs (cancelled reported separately)
  Days to pay  mean(payment_date - invoice_date) over PAID invoices only
  Overdue      invoiced, unpaid, invoice older than OVERDUE_DAYS at the as-of date
  Month        booking month
"""
from __future__ import annotations

from decimal import Decimal

from django.db.models import Avg, Count, Q, QuerySet, Sum

from . import config
from .formatting import group_indian, inr
from .models import DataIssue, Job, PipelineRun
from .pipeline.rules import RULES, TIER_ORDER, TIERS

FILTER_FIELDS = {
    "month": "booking_month",
    "zone": "zone",
    "branch": "branch",
    "salesperson": "salesperson",
    "mode": "mode",
    "direction": "direction",
}

# Rules that point at a branch's own data entry (used for the scorecard and send-back lists).
# Date swapping and FX are process-wide, not something one branch did.
BRANCH_RULES = [
    "DUPLICATE_ROW", "JOB_NO_CONFLICT", "AMOUNT_10X", "IMPLAUSIBLE_MARGIN", "CANCELLED_WITH_AMOUNT",
    "SALESPERSON_ALIAS", "UNKNOWN_SALESPERSON", "ZONE_MISMATCH", "UNKNOWN_BRANCH",
    "INVOICE_BEFORE_BOOKING", "PAYMENT_BEFORE_INVOICE", "PAYMENT_WITHOUT_INVOICE",
    "DELIVERED_NOT_INVOICED", "INVALID_VALUE",
]


def f2(x) -> float:
    return float(Decimal(x or 0).quantize(Decimal("0.01")))


def pct(num, den) -> float | None:
    return round(float(num) / float(den) * 100, 2) if den else None


def cr(x) -> str:
    """₹ in crore, for takeaway sentences."""
    return f"₹{float(x) / 1e7:.2f} Cr"


def lakh_or_cr(x) -> str:
    x = float(x)
    sign = "−" if x < 0 else ""
    x = abs(x)
    return f"{sign}₹{x / 1e7:.2f} Cr" if x >= 1e7 else f"{sign}₹{x / 1e5:.1f} L"


# --------------------------------------------------------------------------- filters

def parse_filters(params) -> dict:
    return {k: params.get(k) for k in FILTER_FIELDS if params.get(k) not in (None, "", "all")}


def filtered_jobs(filters: dict, ignore_month: bool = False) -> QuerySet:
    qs = Job.objects.all()
    for key, value in filters.items():
        if key == "month" and ignore_month:
            continue
        qs = qs.filter(**{FILTER_FIELDS[key]: value})
    return qs


def latest_summary() -> dict:
    run = PipelineRun.objects.order_by("-created_at").first()
    return run.summary if run else {}


# --------------------------------------------------------------------------- KPIs

def _group_aggregates():
    overdue = Q(invoice_date__isnull=False, payment_date__isnull=True, days_outstanding__gt=config.OVERDUE_DAYS)
    return dict(
        revenue=Sum("revenue_inr"),
        cost=Sum("cost_inr"),
        jobs=Count("job_no"),
        avg_days_to_pay=Avg("days_to_pay"),
        paid_invoices=Count("days_to_pay"),
        overdue_count=Count("job_no", filter=overdue),
        overdue_amount=Sum("revenue_inr", filter=overdue),
        open_count=Count("job_no", filter=Q(invoice_date__isnull=False, payment_date__isnull=True)),
        open_amount=Sum("revenue_inr", filter=Q(invoice_date__isnull=False, payment_date__isnull=True)),
        uninvoiced_amount=Sum("revenue_inr", filter=Q(invoice_date__isnull=True)),
    )


def _shape(row: dict) -> dict:
    revenue, cost = row.get("revenue") or 0, row.get("cost") or 0
    gp = Decimal(revenue) - Decimal(cost)
    out = {
        "revenue": f2(revenue),
        "cost": f2(cost),
        "gp": f2(gp),
        "gp_pct": pct(gp, revenue),
        "jobs": row.get("jobs") or 0,
        "avg_days_to_pay": round(row["avg_days_to_pay"], 1) if row.get("avg_days_to_pay") is not None else None,
        "paid_invoices": row.get("paid_invoices") or 0,
        "open_count": row.get("open_count") or 0,
        "open_amount": f2(row.get("open_amount")),
        "overdue_count": row.get("overdue_count") or 0,
        "overdue_amount": f2(row.get("overdue_amount")),
        "uninvoiced_amount": f2(row.get("uninvoiced_amount")),
    }
    return out


def kpis(qs: QuerySet) -> dict:
    live = qs.filter(is_cancelled=False)
    out = _shape(live.aggregate(**_group_aggregates()))
    out["cancelled_jobs"] = qs.filter(is_cancelled=True).count()
    return out


def grouped(qs: QuerySet, *fields: str) -> list[dict]:
    rows = qs.filter(is_cancelled=False).values(*fields).annotate(**_group_aggregates())
    return [{**{f: r[f] for f in fields}, **_shape(r)} for r in rows]


def available_months() -> list[str]:
    return list(Job.objects.order_by("booking_month").values_list("booking_month", flat=True).distinct())


def previous_month(month: str) -> str | None:
    months = available_months()
    if month in months and months.index(month) > 0:
        return months[months.index(month) - 1]
    return None


# --------------------------------------------------------------------------- dashboard

def dashboard(filters: dict) -> dict:
    qs = filtered_jobs(filters)
    current = kpis(qs)

    prev_month = previous_month(filters["month"]) if filters.get("month") else None
    previous = kpis(filtered_jobs({**filters, "month": prev_month})) if prev_month else None

    zones = sorted(grouped(qs, "zone"), key=lambda r: -r["revenue"])
    branches = sorted(grouped(qs, "branch", "zone"), key=lambda r: -r["revenue"])
    people = grouped(qs, "salesperson", "branch")
    for p in people:
        p["avg_job_value"] = round(p["revenue"] / p["jobs"], 2) if p["jobs"] else None
    for key, rank_key in (("revenue", "rank_revenue"), ("gp", "rank_gp")):
        for i, p in enumerate(sorted(people, key=lambda r: -r[key]), start=1):
            p[rank_key] = i
    people.sort(key=lambda r: r["rank_revenue"])

    trend = sorted(grouped(filtered_jobs(filters, ignore_month=True), "booking_month"),
                   key=lambda r: r["booking_month"])

    return {
        "as_of": latest_summary().get("as_of"),
        "filters": filters,
        "kpis": current,
        "previous": previous,
        "previous_month": prev_month,
        "zones": zones,
        "branches": branches,
        "salespeople": people,
        "trend": trend,
        "takeaways": takeaways(filters, qs, current, previous, branches, people),
    }


def plural(n: int, one: str, many: str | None = None) -> str:
    """'1 job', '3 jobs', with Indian digit grouping."""
    return f"{group_indian(n)} {one if n == 1 else (many or one + 's')}"


def takeaways(filters, qs, k, prev, branches, people) -> list[dict]:
    """Plain-English talking points built from the same numbers shown on screen.
    Deterministic templates (no LLM), so they can never state a wrong figure."""
    out = []
    if not k["jobs"]:
        return [{"tone": "neutral", "text": "No jobs match these filters."}]

    line = f"Revenue {cr(k['revenue'])} at {k['gp_pct']:.1f}% GP across {plural(k['jobs'], 'job')}."
    if prev and prev["revenue"]:
        change = (k["revenue"] - prev["revenue"]) / prev["revenue"] * 100
        gp_change = (k["gp_pct"] or 0) - (prev["gp_pct"] or 0)
        line += (f" {'Up' if change >= 0 else 'Down'} {abs(change):.1f}% on the previous month,"
                 f" margin {'+' if gp_change >= 0 else '−'}{abs(gp_change):.1f} pts.")
    out.append({"tone": "neutral", "text": line})

    if k["overdue_amount"]:
        by_cust = list(qs.filter(is_cancelled=False, invoice_date__isnull=False, payment_date__isnull=True,
                                 days_outstanding__gt=config.OVERDUE_DAYS)
                       .values("customer").annotate(amt=Sum("revenue_inr")).order_by("-amt"))
        top3 = by_cust[:3]
        share = sum(float(t["amt"]) for t in top3) / k["overdue_amount"] * 100
        names = ", ".join(t["customer"].replace(" Pvt Ltd", "") for t in top3)
        text = (f"{lakh_or_cr(k['overdue_amount'])} is unpaid for more than {config.OVERDUE_DAYS} days "
                f"({plural(k['overdue_count'], 'invoice')}). ")
        if share >= 40:
            text += f"It is concentrated: {names} {'holds' if len(top3) == 1 else 'hold'} {share:.0f}% of it."
        else:
            text += (f"It is spread across {plural(len(by_cust), 'customer')} (largest: {top3[0]['customer'].replace(' Pvt Ltd', '')}, "
                     f"{lakh_or_cr(top3[0]['amt'])}), so this is a collections-process issue, not one bad account.")
        out.append({"tone": "bad", "text": text})

    unbilled = qs.filter(status="Delivered", invoice_date__isnull=True).aggregate(n=Count("job_no"), amt=Sum("revenue_inr"))
    if unbilled["n"]:
        out.append({"tone": "bad", "text": (
            f"{plural(unbilled['n'], 'delivered job')} worth {lakh_or_cr(unbilled['amt'])} "
            f"{'has' if unbilled['n'] == 1 else 'have'} no invoice. Billing {'it' if unbilled['n'] == 1 else 'them'} is the quickest money to recover.")})

    losses = qs.filter(is_cancelled=False, gp_inr__lt=0)
    n_loss = losses.count()
    if n_loss:
        lost = losses.aggregate(s=Sum("gp_inr"))["s"]
        booked = losses.filter(status="Booked").count()
        text = f"{plural(n_loss, 'job')} {'loses' if n_loss == 1 else 'lose'} money (total {lakh_or_cr(lost)} GP)."
        if booked:
            who = "It is" if n_loss == 1 else f"{booked} {'is' if booked == 1 else 'are'}"
            text += f" {who} still only booked and can be re-quoted before shipping."
        out.append({"tone": "warn", "text": text})

    if len(branches) >= 2 and k["gp_pct"] is not None:
        worst = min(branches, key=lambda b: b["gp_pct"] if b["gp_pct"] is not None else 999)
        best = max(branches, key=lambda b: b["gp_pct"] if b["gp_pct"] is not None else -999)
        out.append({"tone": "warn", "text": (
            f"Lowest margin: {worst['branch']} at {worst['gp_pct']:.1f}% vs {k['gp_pct']:.1f}% overall; "
            f"best is {best['branch']} at {best['gp_pct']:.1f}%.")})

    if len(people) >= 2:
        top = min(people, key=lambda p: p["rank_gp"])
        out.append({"tone": "good", "text": (
            f"Top salesperson by GP: {top['salesperson']} ({top['branch']}), {lakh_or_cr(top['gp'])} GP on {lakh_or_cr(top['revenue'])} revenue.")})
    return out


# --------------------------------------------------------------------------- exceptions

def exception_categories(filters: dict) -> list[dict]:
    """Jobs that need someone to act on the business (collect, bill, re-price, update).
    Data-entry problems (10x amounts, date conflicts, cancelled-with-amounts) are not here:
    they belong to the data quality report. The month filter is deliberately ignored:
    this is a to-do list as of the data date, and most overdue invoices belong
    to earlier months."""
    qs = filtered_jobs(filters, ignore_month=True)
    live = qs.filter(is_cancelled=False)
    od = config.OVERDUE_DAYS

    def rows(queryset, amount_field, age_field, action, detail=None, order=None):
        out = []
        for j in queryset.order_by(*(order or [f"-{amount_field}"])):
            out.append({
                "job_no": j.job_no, "booking_date": j.booking_date.isoformat(), "branch": j.branch, "zone": j.zone,
                "salesperson": j.salesperson, "customer": j.customer, "mode": j.mode, "direction": j.direction,
                "route": f"{j.origin} → {j.destination}", "status": j.status,
                "revenue": f2(j.revenue_inr), "gp": f2(j.gp_inr), "amount": f2(getattr(j, amount_field)),
                "age_days": getattr(j, age_field) if age_field else None,
                "invoice_date": j.invoice_date.isoformat() if j.invoice_date else None,
                "action": action(j) if callable(action) else action,
                "detail": detail(j) if detail else "",
            })
        return out

    cats = [
        {
            "key": "overdue", "title": f"Unpaid > {od} days", "tone": "bad",
            "description": f"Invoiced, not paid, and the invoice is more than {od} days old at the data date.",
            "rows": rows(live.filter(invoice_date__isnull=False, payment_date__isnull=True, days_outstanding__gt=od),
                         "revenue_inr", "days_outstanding",
                         lambda j: "Escalate: 90+ days" if j.days_outstanding > 90 else "Chase payment",
                         lambda j: f"Invoiced {j.invoice_date:%d %b}, {j.days_outstanding} days ago"),
        },
        {
            "key": "not_invoiced", "title": "Delivered, not invoiced", "tone": "bad",
            "description": "Service performed but no invoice recorded: unbilled revenue.",
            "rows": rows(qs.filter(status="Delivered", invoice_date__isnull=True), "revenue_inr", "booking_age_days",
                         "Raise invoice", lambda j: f"Booked {j.booking_date:%d %b}, {j.booking_age_days} days ago"),
        },
        {
            "key": "negative_margin", "title": "Negative margin", "tone": "warn",
            "description": "Cost is higher than revenue (after correcting 10x entry errors).",
            "rows": rows(live.filter(gp_inr__lt=0), "gp_inr", None,
                         lambda j: "Re-quote before it ships" if j.status == "Booked" else "Review costing / pricing",
                         lambda j: f"GP {float(j.gp_inr / j.revenue_inr * 100):.1f}% ({j.status})",
                         order=["gp_inr"]),
        },
        {
            "key": "stale", "title": "Status may be stale", "tone": "watch", "watch": True,
            "description": (f"Still 'Booked' {config.STALE_BOOKED_DAYS}+ days, or 'In transit' "
                            f"{config.STALE_IN_TRANSIT_DAYS}+ days after booking. Thresholds need ops sign-off."),
            "rows": rows(live.filter(Q(status="Booked", booking_age_days__gt=config.STALE_BOOKED_DAYS) |
                                     Q(status="In transit", booking_age_days__gt=config.STALE_IN_TRANSIT_DAYS)),
                         "revenue_inr", "booking_age_days", "Update status",
                         lambda j: f"{j.status} for {j.booking_age_days} days", order=["-booking_age_days"]),
        },
    ]
    for c in cats:
        c.setdefault("watch", False)
        c["count"] = len(c["rows"])
        c["amount"] = round(sum(r["amount"] for r in c["rows"]), 2)
    return cats


# --------------------------------------------------------------------------- data quality

def data_quality() -> dict:
    summary = latest_summary()
    counts = summary.get("rule_counts", {})
    rules = []
    for rule_id, meta in RULES.items():
        n = counts.get(rule_id, 0)
        if not n:
            continue
        issues = DataIssue.objects.filter(rule=rule_id)
        examples = list(issues.values("job_no", "branch", "field", "raw_value", "clean_value", "note")[:4])
        by_branch = dict(issues.exclude(branch="").values_list("branch").annotate(n=Count("id")).order_by("-n"))
        rules.append({
            "id": rule_id, **meta, "tier_label": TIERS[meta["tier"]]["label"], "count": n,
            "jobs": issues.values("job_no").distinct().count(),
            "branch_scope": rule_id in BRANCH_RULES,
            "examples": examples, "by_branch": by_branch,
        })

    jobs_per_branch = dict(Job.objects.values_list("branch").annotate(n=Count("job_no")))
    scorecard = []
    for branch, n_jobs in jobs_per_branch.items():
        br = DataIssue.objects.filter(branch=branch, rule__in=BRANCH_RULES)
        n_issues = br.count()
        scorecard.append({
            "branch": branch,
            "zone": Job.objects.filter(branch=branch).values_list("zone", flat=True).first(),
            "jobs": n_jobs,
            "issues": n_issues,
            "per_100_jobs": round(n_issues / n_jobs * 100, 1),
            "by_rule": dict(br.values_list("rule").annotate(n=Count("id"))),
        })
    scorecard.sort(key=lambda r: -r["per_100_jobs"])

    live_total = Job.objects.filter(is_cancelled=False).aggregate(s=Sum("revenue_inr"))["s"] or 0
    by_tier = {r["dq_status"]: r for r in Job.objects.values("dq_status").annotate(
        jobs=Count("job_no"), revenue=Sum("revenue_inr", filter=Q(is_cancelled=False)),
        gp=Sum("gp_inr", filter=Q(is_cancelled=False)))}
    tiers = []
    for key in TIER_ORDER:
        row = by_tier.get(key, {})
        rev = float(row.get("revenue") or 0)
        tiers.append({
            "key": key, **TIERS[key], "jobs": row.get("jobs", 0),
            "revenue": round(rev, 2), "gp": f2(row.get("gp") or 0),
            "revenue_share": round(rev / float(live_total) * 100, 1) if live_total else 0,
            "rules": [{"id": rid, "title": m["title"], "count": counts.get(rid, 0)}
                      for rid, m in RULES.items() if m["tier"] == key],
        })

    before, after = summary["before_after"]["before"], summary["before_after"]["after"]
    return {
        "tiers": tiers,
        "summary": summary,
        "headline": {
            "before": before, "after": after,
            "revenue_change": round(after["revenue"] - before["revenue"], 2),
            "gp_change": round(after["gp"] - before["gp"], 2),
            "gp_pct_change": round(after["gp_pct"] - before["gp_pct"], 2),
        },
        "rules": rules,
        "scorecard": scorecard,
    }


def send_back_rows(branch: str | None) -> list[dict]:
    qs = DataIssue.objects.filter(rule__in=BRANCH_RULES)
    if branch:
        qs = qs.filter(branch=branch)
    return [
        {"branch": i.branch, "job_no": i.job_no, "issue": RULES[i.rule]["title"], "field": i.field,
         "value_in_sheet": i.raw_value, "value_used": i.clean_value, "note": i.note,
         "who_resolves": TIERS[RULES[i.rule]["tier"]]["label"],
         "please": RULES[i.rule]["fix_at_source"]}
        for i in qs.order_by("branch", "rule", "job_no")
    ]


def meta() -> dict:
    summary = latest_summary()
    counts = summary.get("rule_counts", {})
    return {
        "as_of": summary.get("as_of"),
        "months": available_months(),
        "zones": list(Job.objects.order_by("zone").values_list("zone", flat=True).distinct()),
        "branches": list(Job.objects.order_by("zone", "branch").values("branch", "zone").distinct()),
        "salespeople": list(Job.objects.order_by("salesperson").values("salesperson", "branch").distinct()),
        "modes": ["Air", "Sea"],
        "directions": ["Export", "Import"],
        "trust": {
            "rows_read": summary.get("rows_read"),
            "unique_jobs": summary.get("unique_jobs"),
            "live_jobs": summary.get("live_jobs"),
            "amounts_corrected": counts.get("AMOUNT_10X", 0),
            "dates_corrected": counts.get("DATE_DAY_MONTH_SWAPPED", 0),
            "duplicates_removed": counts.get("DUPLICATE_ROW", 0),
            "converted_jobs": counts.get("FOREIGN_CURRENCY", 0),
            "flagged_jobs": sum(counts.get(r, 0) for r in ("INVOICE_BEFORE_BOOKING", "DELIVERED_NOT_INVOICED",
                                                          "CANCELLED_WITH_AMOUNT", "IMPLAUSIBLE_MARGIN")),
            "fx": summary.get("fx"),
        },
        "thresholds": {"overdue_days": config.OVERDUE_DAYS, "month_basis": config.MONTH_BASIS},
    }


def job_detail(job_no: str) -> dict | None:
    j = Job.objects.filter(job_no=job_no).first()
    if not j:
        return None
    issues = list(DataIssue.objects.filter(job_no=job_no).values("rule", "field", "raw_value", "clean_value", "note", "confidence"))
    for i in issues:
        i["title"] = RULES.get(i["rule"], {}).get("title", i["rule"])
        i["action"] = RULES.get(i["rule"], {}).get("action", "")
        i["tier"] = RULES.get(i["rule"], {}).get("tier", "")
    return {
        "dq_status": j.dq_status, "dq_label": TIERS[j.dq_status]["label"], "dq_answer": TIERS[j.dq_status]["answer"],
        "job_no": j.job_no, "source_row": j.source_row, "booking_date": j.booking_date.isoformat(),
        "branch": j.branch, "zone": j.zone, "salesperson": j.salesperson, "customer": j.customer,
        "mode": j.mode, "direction": j.direction, "origin": j.origin, "destination": j.destination,
        "status": j.status, "currency": j.currency, "fx_rate": float(j.fx_rate),
        "revenue_orig": f2(j.revenue_orig), "cost_orig": f2(j.cost_orig),
        "revenue_inr": f2(j.revenue_inr), "cost_inr": f2(j.cost_inr), "gp_inr": f2(j.gp_inr),
        "gp_pct": pct(j.gp_inr, j.revenue_inr),
        "invoice_date": j.invoice_date.isoformat() if j.invoice_date else None,
        "payment_date": j.payment_date.isoformat() if j.payment_date else None,
        "days_to_pay": j.days_to_pay, "days_outstanding": j.days_outstanding,
        "is_cancelled": j.is_cancelled, "raw": j.raw, "issues": issues,
        "revenue_inr_label": inr(j.revenue_inr),
    }
