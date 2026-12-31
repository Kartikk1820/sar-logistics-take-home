import json
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Count
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from .models import Enquiry
from .serializers import EnquirySerializer, TransitionSerializer, today


User = get_user_model()


def visible_to(user, owner: str | None = None):
    """The one place that decides who sees what. Salespeople see their own enquiries;
    staff (the sales head) see everyone's and may narrow it to one salesperson with `owner`
    (a username). For everyone else `owner` is ignored, so it can't be used to peek."""
    qs = Enquiry.objects.select_related("owner").prefetch_related("events")
    if not user.is_staff:
        return qs.filter(owner=user)
    return qs.filter(owner__username=owner) if owner else qs


class EnquiryViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin,
                     mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """No delete endpoint: enquiries are closed as Won/Lost, never erased.
    Someone else's enquiry is a 404, not a 403, so ids can't be probed."""

    serializer_class = EnquirySerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        p = self.request.query_params
        qs = visible_to(self.request.user, p.get("owner"))
        if p.get("stage"):
            qs = qs.filter(stage=p["stage"])
        if p.get("q"):
            qs = qs.filter(customer_name__icontains=p["q"])
        return qs

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        enquiry = self.get_object()
        s = TransitionSerializer(data=request.data, context={"enquiry": enquiry, "request": request})
        s.is_valid(raise_exception=True)
        s.save()
        # Re-read: get_object() came with a prefetched (now stale) events list.
        return Response(EnquirySerializer(visible_to(request.user).get(pk=enquiry.pk)).data)

    @action(detail=False, methods=["get"])
    def followups(self, request):
        t = today()
        base = visible_to(request.user, request.query_params.get("owner"))
        qs = base.filter(stage__in=Enquiry.OPEN_STAGES)
        ser = lambda q: EnquirySerializer(q, many=True).data  # noqa: E731
        stages = dict(base.values_list("stage").annotate(n=Count("id")))
        return Response({
            "today": t.isoformat(),
            "overdue": ser(qs.filter(follow_up_date__lt=t).order_by("follow_up_date")),
            "due_today": ser(qs.filter(follow_up_date=t)),
            "upcoming": ser(qs.filter(follow_up_date__gt=t, follow_up_date__lte=t + timedelta(days=7))),
            "stage_counts": {s: stages.get(s, 0) for s in Enquiry.Stage.values},
        })


@api_view(["GET"])
def enquiry_meta(request):
    data = settings.DATA_DIR
    ports = json.loads((data / "ports.json").read_text())
    customers = json.loads((data / "customers.json").read_text())["customers"]
    people = []
    if request.user.is_staff:  # only the sales head gets the list of people to pick from
        people = [{"username": u.username, "name": u.get_full_name(), "branch": u.profile.branch}
                  for u in User.objects.filter(is_staff=False, profile__isnull=False).select_related("profile")
                  .order_by("first_name", "last_name")]
    return Response({
        "today": today().isoformat(),
        "salespeople": people,
        "customers": customers,
        "ports": {m: [{"code": k, "name": v} for k, v in ports[m].items()] for m in ("Air", "Sea")},
        "stages": Enquiry.Stage.values,
        "lost_reasons": Enquiry.LostReason.values,
        "volume_units": {"Air": [{"value": "kg", "label": "kg"}],
                         "Sea": [{"value": "teu", "label": "TEU (FCL)"}, {"value": "cbm", "label": "CBM (LCL)"}]},
        "transitions": {k: sorted(v) for k, v in TransitionSerializer.ALLOWED.items()},
    })
