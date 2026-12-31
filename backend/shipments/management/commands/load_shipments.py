from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from shipments import config
from shipments.models import DataIssue, Job, PipelineRun
from shipments.pipeline.core import run_pipeline

JOB_FIELDS = [f.name for f in Job._meta.get_fields() if f.name != "raw"]


class Command(BaseCommand):
    help = "Clean the raw shipments spreadsheet and (re)load jobs, issues and the summary."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(config.RAW_FILE), help="Path to the .xlsx file")

    @transaction.atomic
    def handle(self, *args, **opts):
        result = run_pipeline(Path(opts["file"]))
        DataIssue.objects.all().delete()
        Job.objects.all().delete()
        PipelineRun.objects.all().delete()

        cents = Decimal("0.01")
        jobs = []
        for j in result.jobs:
            data = {k: j[k] for k in JOB_FIELDS if k in j}
            data["source_row"] = j.get("source_row") or 0
            for k in ("revenue_orig", "cost_orig", "revenue_inr", "cost_inr", "gp_inr"):
                data[k] = Decimal(data[k]).quantize(cents)
            jobs.append(Job(**data, raw=result.raw_rows[j["job_no"]]))
        Job.objects.bulk_create(jobs, batch_size=500)
        DataIssue.objects.bulk_create(
            [DataIssue(**{k: (v if v is not None else "") if k != "source_row" else v for k, v in i.items()})
             for i in result.issues],
            batch_size=1000,
        )
        PipelineRun.objects.create(source_file=result.summary["source_file"], summary=result.summary)

        after = result.summary["before_after"]["after"]
        self.stdout.write(self.style.SUCCESS(
            f"Loaded {len(jobs)} jobs ({result.summary['live_jobs']} live), {len(result.issues)} issues. "
            f"Revenue ₹{after['revenue'] / 1e7:.2f} Cr, GP ₹{after['gp'] / 1e7:.2f} Cr ({after['gp_pct']:.2f}%). "
            f"As of {result.summary['as_of']}."
        ))
