import json
import tempfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import openpyxl
from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from . import config
from .models import DataIssue, Job
from .pipeline.core import run_pipeline
from .pipeline.dates import candidates

REFERENCE = json.loads((settings.REPO_DIR / "analysis" / "reference_totals.json").read_text())


class DateCandidateTests(SimpleTestCase):
    def test_text_dates_are_day_first(self):
        c = candidates("15/11/2026")
        self.assertEqual((c.kind, c.as_is, c.swapped), ("text", date(2026, 11, 15), date(2026, 11, 15)))

    def test_excel_date_with_day_le_12_has_swapped_reading(self):
        c = candidates(datetime(2026, 3, 11))  # Excel turned '03/11/2026' into 11 March
        self.assertTrue(c.swappable)
        self.assertEqual(c.swapped, date(2026, 11, 3))

    def test_same_day_and_month_is_not_ambiguous(self):
        self.assertFalse(candidates(datetime(2026, 10, 10)).swappable)

    def test_blank(self):
        self.assertEqual(candidates(None).kind, "blank")


class PipelineTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.result = run_pipeline()
        cls.jobs = {j["job_no"]: j for j in cls.result.jobs}
        cls.live = [j for j in cls.result.jobs if not j["is_cancelled"]]

    def rule(self, name):
        return [i for i in self.result.issues if i["rule"] == name]

    def test_duplicates_removed(self):
        self.assertEqual(self.result.summary["rows_read"], 1530)
        self.assertEqual(len(self.jobs), 1500)
        self.assertEqual(len(self.rule("DUPLICATE_ROW")), 30)

    def test_every_booking_inside_window(self):
        for j in self.result.jobs:
            self.assertTrue(date(2026, 9, 1) <= j["booking_date"] <= date(2026, 11, 30), j["job_no"])

    def test_known_swapped_date(self):
        self.assertEqual(self.jobs["SAR27047"]["booking_date"], date(2026, 11, 3))

    def test_no_negative_payment_durations(self):
        self.assertTrue(all(j["days_to_pay"] is None or j["days_to_pay"] >= 0 for j in self.result.jobs))

    def test_salesperson_names_resolve_to_roster(self):
        names = {j["salesperson"] for j in self.result.jobs}
        self.assertEqual(len(names), 24)
        self.assertNotIn("RAHUL SHARMA", names)
        self.assertEqual(len(self.rule("SALESPERSON_ALIAS")), 34)

    def test_each_branch_has_one_zone(self):
        zones = {}
        for j in self.result.jobs:
            zones.setdefault(j["branch"], set()).add(j["zone"])
        self.assertTrue(all(len(z) == 1 for z in zones.values()))
        self.assertEqual(zones["Pune"], {"West"})

    def test_ten_x_corrections(self):
        self.assertEqual(self.jobs["SAR27487"]["revenue_orig"], Decimal("544510"))   # was 54,45,100
        self.assertEqual(self.jobs["SAR27266"]["cost_orig"], Decimal("140000"))      # was 14,00,000
        corrected = [j for j in self.result.jobs if j["amount_corrected"]]
        self.assertEqual(len(corrected), 9)
        for j in corrected:
            margin = j["gp_inr"] / j["revenue_inr"]
            self.assertTrue(Decimal("0.05") < margin < Decimal("0.25"), j["job_no"])

    def test_currency_converted(self):
        usd = next(j for j in self.result.jobs if j["currency"] == "USD")
        self.assertEqual(usd["revenue_inr"], (usd["revenue_orig"] * usd["fx_rate"]).quantize(Decimal("0.01")))
        self.assertEqual(len(self.rule("FOREIGN_CURRENCY")), 120)

    def test_waterfall_reconciles_with_jobs(self):
        last = self.result.summary["waterfall"][-1]
        self.assertAlmostEqual(last["revenue"], float(sum(j["revenue_inr"] for j in self.live)), places=2)
        self.assertEqual(last["rows"], len(self.live))

    def test_matches_independent_pandas_implementation(self):
        s = self.result.summary
        after = s["before_after"]["after"]
        self.assertAlmostEqual(s["waterfall"][0]["revenue"], REFERENCE["raw_revenue"], delta=1)
        self.assertEqual(s["live_jobs"], REFERENCE["live_jobs"])
        self.assertAlmostEqual(after["revenue"], REFERENCE["revenue"], delta=1)   # within ₹1 (paise rounding)
        self.assertAlmostEqual(after["gp"], REFERENCE["gp"], delta=1)
        self.assertEqual(s["as_of"], REFERENCE["as_of"])
        months = {}
        for j in self.live:
            months[j["booking_month"]] = months.get(j["booking_month"], 0) + 1
        self.assertEqual(months, REFERENCE["jobs_by_month"])


class PaymentWithoutInvoiceTests(SimpleTestCase):
    """This extract has no paid-but-uninvoiced jobs, so the rule is tested on a copy of the
    sheet with one invoice date blanked out."""

    def test_clean_extract_has_none(self):
        issues = run_pipeline().issues
        self.assertEqual([i for i in issues if i["rule"] == "PAYMENT_WITHOUT_INVOICE"], [])

    def test_blank_invoice_on_a_paid_job_is_flagged_and_kept_out_of_days_to_pay(self):
        wb = openpyxl.load_workbook(config.RAW_FILE)
        ws = wb.worksheets[0]
        header = [c.value for c in ws[1]]
        col = {name: header.index(name) for name in ("job_no", "invoice_date", "payment_date", "status")}
        seen = {}
        for row in ws.iter_rows(min_row=2):
            seen[row[col["job_no"]].value] = seen.get(row[col["job_no"]].value, 0) + 1
        target = next(row for row in ws.iter_rows(min_row=2)
                      if row[col["payment_date"]].value and row[col["invoice_date"]].value
                      and row[col["status"]].value != "Cancelled" and seen[row[col["job_no"]].value] == 1)
        job_no = target[col["job_no"]].value
        target[col["invoice_date"]].value = None
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "shipments.xlsx"
            wb.save(path)
            result = run_pipeline(path)
        flagged = [i["job_no"] for i in result.issues if i["rule"] == "PAYMENT_WITHOUT_INVOICE"]
        self.assertEqual(flagged, [job_no])
        job = next(j for j in result.jobs if j["job_no"] == job_no)
        self.assertIsNone(job["days_to_pay"])
        self.assertIsNone(job["days_outstanding"])


class ApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("load_shipments", verbosity=0)

    def get(self, url):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, r.content[:300])
        return r.json()

    def test_kpis_match_reference(self):
        k = self.get("/api/dashboard/")["kpis"]
        self.assertAlmostEqual(k["revenue"], REFERENCE["revenue"], delta=1)
        self.assertAlmostEqual(k["gp"], REFERENCE["gp"], delta=1)
        self.assertEqual(k["gp_pct"], REFERENCE["gp_pct"])
        self.assertEqual(k["jobs"], REFERENCE["live_jobs"])
        self.assertEqual(k["avg_days_to_pay"], REFERENCE["avg_days_to_pay"])
        self.assertEqual(k["overdue_count"], REFERENCE["overdue_count"])

    def test_zone_revenue_matches_reference_and_sums_to_total(self):
        d = self.get("/api/dashboard/")
        zones = {z["zone"]: z["revenue"] for z in d["zones"]}
        for zone, rev in REFERENCE["revenue_by_zone"].items():
            self.assertAlmostEqual(zones[zone], rev, delta=1)
        self.assertAlmostEqual(sum(zones.values()), d["kpis"]["revenue"], delta=0.05)

    def test_gp_pct_is_weighted_not_averaged(self):
        k = self.get("/api/dashboard/?zone=North")["kpis"]
        self.assertAlmostEqual(k["gp_pct"], k["gp"] / k["revenue"] * 100, places=1)

    def test_days_to_pay_ignores_unpaid_invoices(self):
        paid = Job.objects.filter(is_cancelled=False, days_to_pay__isnull=False)
        expected = round(sum(paid.values_list("days_to_pay", flat=True)) / paid.count(), 1)
        self.assertEqual(self.get("/api/dashboard/")["kpis"]["avg_days_to_pay"], expected)

    def test_filters_and_previous_month(self):
        d = self.get("/api/dashboard/?month=2026-11&zone=West&mode=Sea")
        self.assertEqual(d["previous_month"], "2026-10")
        self.assertEqual(d["kpis"]["jobs"], Job.objects.filter(
            booking_month="2026-11", zone="West", mode="Sea", is_cancelled=False).count())

    def test_exceptions_ignore_month_filter(self):
        all_months = self.get("/api/exceptions/")["categories"]
        nov = self.get("/api/exceptions/?month=2026-11")
        self.assertTrue(nov["month_ignored"])
        self.assertEqual([c["count"] for c in all_months], [c["count"] for c in nov["categories"]])
        counts = {c["key"]: c["count"] for c in all_months}
        self.assertEqual(counts["negative_margin"], REFERENCE["negative_margin_jobs"])
        self.assertEqual(counts["not_invoiced"], REFERENCE["delivered_not_invoiced"])

    def test_csv_exports(self):
        r = self.client.get("/api/exceptions/overdue.csv")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode("utf-8-sig").count("\n"), 175 + 1)
        r = self.client.get("/api/data-quality/send-back.csv?branch=Mumbai")
        self.assertIn("Salesperson name spelled several ways", r.content.decode("utf-8-sig"))

    def test_data_quality_report(self):
        q = self.get("/api/data-quality/")
        rules = {r["id"]: r for r in q["rules"]}
        self.assertEqual(rules["AMOUNT_10X"]["count"], 9)
        self.assertEqual(rules["ZONE_MISMATCH"]["count"], 6)
        self.assertTrue(all(r["examples"] for r in q["rules"]))

    def test_job_detail_shows_raw_and_issues(self):
        j = self.get("/api/jobs/SAR27487/")
        self.assertEqual(j["issues"][0]["rule"], "AMOUNT_10X")
        self.assertIn("5445100", j["raw"]["revenue"].replace(",", ""))


class FourWayVerdictTests(TestCase):
    """Every job gets exactly one of: correct / fixed by us / needs input / not ours."""

    @classmethod
    def setUpTestData(cls):
        call_command("load_shipments", verbosity=0)

    def test_tiers_cover_every_job_and_all_revenue(self):
        from django.db.models import Sum
        d = self.client.get("/api/data-quality/").json()
        self.assertEqual([t["key"] for t in d["tiers"]], ["clean", "fixed", "ask", "not_ours"])
        self.assertEqual(sum(t["jobs"] for t in d["tiers"]), 1500)
        total = float(Job.objects.filter(is_cancelled=False).aggregate(s=Sum("revenue_inr"))["s"])
        self.assertAlmostEqual(sum(t["revenue"] for t in d["tiers"]), total, delta=1)

    def test_verdict_is_hardest_tier_of_its_issues(self):
        from shipments.pipeline.rules import RULES, TIER_ORDER
        rank = {t: n for n, t in enumerate(TIER_ORDER)}
        worst = {}
        for i in DataIssue.objects.all():
            t = RULES[i.rule]["tier"]
            if rank[t] > rank[worst.get(i.job_no, "clean")]:
                worst[i.job_no] = t
        for j in Job.objects.all():
            self.assertEqual(j.dq_status, worst.get(j.job_no, "clean"), j.job_no)

    def test_known_rows(self):
        get = lambda n: self.client.get(f"/api/jobs/{n}/").json()
        self.assertEqual(get("SAR27487")["dq_status"], "ask")         # 10x amount, branch must confirm
        unbilled = Job.objects.filter(status="Delivered", invoice_date__isnull=True).first()
        self.assertEqual(unbilled.dq_status, "not_ours")              # only Accounts can invoice
        self.assertTrue(Job.objects.filter(dq_status="clean").exists())
        for j in Job.objects.filter(dq_status="clean")[:50]:
            self.assertFalse(DataIssue.objects.filter(job_no=j.job_no).exists())

    def test_every_rule_has_a_valid_tier(self):
        from shipments.pipeline.rules import RULES, TIERS
        for rid, meta in RULES.items():
            self.assertIn(meta["tier"], TIERS, rid)
            self.assertNotEqual(meta["tier"], "clean", rid)
