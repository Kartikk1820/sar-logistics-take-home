import csv

from django.http import Http404, HttpResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import services


def _csv(filename: str, rows: list[dict], columns: list[str]) -> HttpResponse:
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.write("\ufeff")  # BOM so Excel opens ₹ and names correctly
    w = csv.DictWriter(resp, fieldnames=columns, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    return resp


@api_view(["GET"])
def meta(request):
    return Response(services.meta())


@api_view(["GET"])
def dashboard(request):
    return Response(services.dashboard(services.parse_filters(request.query_params)))


@api_view(["GET"])
def exceptions(request):
    filters = services.parse_filters(request.query_params)
    return Response({
        "as_of": services.latest_summary().get("as_of"),
        "month_ignored": "month" in filters,
        "categories": services.exception_categories(filters),
    })


@api_view(["GET"])
def exceptions_csv(request, key):
    filters = services.parse_filters(request.query_params)
    cat = next((c for c in services.exception_categories(filters) if c["key"] == key), None)
    if not cat:
        raise Http404("Unknown exception category")
    cols = ["job_no", "booking_date", "zone", "branch", "salesperson", "customer", "mode", "direction",
            "route", "status", "revenue", "gp", "invoice_date", "age_days", "detail", "action"]
    return _csv(f"exceptions-{key}.csv", cat["rows"], cols)


@api_view(["GET"])
def data_quality(request):
    return Response(services.data_quality())


@api_view(["GET"])
def send_back_csv(request):
    branch = request.query_params.get("branch") or None
    rows = services.send_back_rows(branch)
    cols = ["branch", "job_no", "issue", "who_resolves", "field", "value_in_sheet", "value_used", "note", "please"]
    return _csv(f"data-issues-{(branch or 'all-branches').lower()}.csv", rows, cols)


@api_view(["GET"])
def job_detail(request, job_no):
    data = services.job_detail(job_no)
    if not data:
        raise Http404("Job not found")
    return Response(data)
