import os
from datetime import datetime, timedelta, timezone as dt_tz
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone

from accounts.models import Profile
from .models import Enquiry

User = get_user_model()
PW = "test-only-pw-9f3k2"  # exists only inside these tests


def make_user(username, first, last, branch, staff=False):
    u = User.objects.create_user(username=username, password=PW, first_name=first, last_name=last, is_staff=staff)
    Profile.objects.create(user=u, branch=branch)
    return u


def payload(**over):
    p = {
        "customer_name": "Test Exports Pvt Ltd", "contact_name": "A Kumar", "contact_phone": "9820000000",
        "mode": "Air", "direction": "Export", "origin": "bom", "destination": "JFK",
        "volume_value": "500", "volume_unit": "kg", "follow_up_date": timezone.localdate().isoformat(),
    }
    p.update(over)
    return p


class Base(TestCase):
    def setUp(self):
        cache.clear()  # login throttle state
        self.rahul = make_user("rahul.sharma", "Rahul", "Sharma", "Mumbai")
        self.priya = make_user("priya.nair", "Priya", "Nair", "Mumbai")
        self.head = make_user("sales.head", "Sales", "Head", "", staff=True)
        self.c = Client()
        self.c.force_login(self.rahul)

    def post(self, url, data, client=None):
        return (client or self.c).post(url, data, content_type="application/json")


class AuthTests(Base):
    def test_anonymous_gets_401_everywhere(self):
        anon = Client()
        for url in ("/api/enquiries/", "/api/enquiries/followups/", "/api/enquiries/meta/"):
            self.assertEqual(anon.get(url).status_code, 401, url)
        self.assertEqual(self.post("/api/enquiries/", payload(), client=anon).status_code, 401)

    def test_login_logout_and_me(self):
        anon = Client()
        self.assertFalse(anon.get("/api/auth/me/").json()["authenticated"])
        r = self.post("/api/auth/login/", {"username": "rahul.sharma", "password": PW}, client=anon)
        self.assertEqual(r.status_code, 200, r.content)
        me = anon.get("/api/auth/me/").json()
        self.assertEqual((me["name"], me["branch"], me["is_staff"]), ("Rahul Sharma", "Mumbai", False))
        self.assertEqual(anon.get("/api/enquiries/").status_code, 200)
        self.post("/api/auth/logout/", {}, client=anon)
        self.assertEqual(anon.get("/api/enquiries/").status_code, 401)

    def test_wrong_credentials_give_one_generic_message(self):
        anon = Client()
        a = self.post("/api/auth/login/", {"username": "rahul.sharma", "password": "nope"}, client=anon)
        b = self.post("/api/auth/login/", {"username": "ghost", "password": "nope"}, client=anon)
        self.assertEqual((a.status_code, b.status_code), (400, 400))
        self.assertEqual(a.json(), b.json())  # cannot tell "no such user" from "wrong password"

    def test_login_is_rate_limited(self):
        anon = Client()
        codes = [self.post("/api/auth/login/", {"username": "x", "password": "y"}, client=anon).status_code for _ in range(12)]
        self.assertIn(429, codes)

    def test_csrf_is_enforced_on_writes(self):
        strict = Client(enforce_csrf_checks=True)
        r = strict.post("/api/auth/login/", {"username": "rahul.sharma", "password": PW}, content_type="application/json")
        self.assertEqual(r.status_code, 403)  # no CSRF token
        strict.get("/api/auth/me/")  # plants the cookie
        token = strict.cookies["csrftoken"].value
        r = strict.post("/api/auth/login/", {"username": "rahul.sharma", "password": PW},
                        content_type="application/json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 200, r.content)
        # a logged-in session still cannot write without the token
        r = strict.post("/api/enquiries/", payload(), content_type="application/json")
        self.assertEqual(r.status_code, 403)


class ScopingTests(Base):
    def setUp(self):
        super().setUp()
        self.mine = self.post("/api/enquiries/", payload()).json()
        self.pc = Client()
        self.pc.force_login(self.priya)
        self.theirs = self.post("/api/enquiries/", payload(customer_name="Priya's Customer"), client=self.pc).json()

    def test_each_salesperson_sees_only_their_own(self):
        mine = self.c.get("/api/enquiries/").json()
        self.assertEqual([e["customer_name"] for e in mine], ["Test Exports Pvt Ltd"])
        f = self.pc.get("/api/enquiries/followups/").json()
        self.assertEqual([e["customer_name"] for e in f["due_today"]], ["Priya's Customer"])
        self.assertEqual(sum(f["stage_counts"].values()), 1)

    def test_someone_elses_enquiry_is_404_for_read_edit_and_transition(self):
        url = f"/api/enquiries/{self.theirs['id']}/"
        self.assertEqual(self.c.get(url).status_code, 404)
        self.assertEqual(self.c.patch(url, {"notes": "x"}, content_type="application/json").status_code, 404)
        self.assertEqual(self.post(url + "transition/", {"to_stage": "Lost", "lost_reason": "Price"}).status_code, 404)
        self.assertEqual(Enquiry.objects.get(pk=self.theirs["id"]).stage, "New")

    def test_owner_comes_from_the_session_not_the_request(self):
        r = self.post("/api/enquiries/", payload(owner=self.priya.pk, owner_name="Priya Nair", branch="Delhi"))
        self.assertEqual(r.status_code, 201, r.content)
        e = Enquiry.objects.get(pk=r.json()["id"])
        self.assertEqual((e.owner, e.branch), (self.rahul, "Mumbai"))

    def test_staff_sees_everyone(self):
        hc = Client()
        hc.force_login(self.head)
        self.assertEqual(len(hc.get("/api/enquiries/").json()), 2)


class StaffFilterTests(Base):
    def test_staff_can_pick_one_salesperson_others_cannot_peek(self):
        self.post("/api/enquiries/", payload(customer_name="Rahul's"))
        pc = Client(); pc.force_login(self.priya)
        self.post("/api/enquiries/", payload(customer_name="Priya's"), client=pc)
        hc = Client(); hc.force_login(self.head)
        names = lambda r: sorted(e["customer_name"] for e in r.json())
        self.assertEqual(names(hc.get("/api/enquiries/")), ["Priya's", "Rahul's"])
        self.assertEqual(names(hc.get("/api/enquiries/?owner=priya.nair")), ["Priya's"])
        f = hc.get("/api/enquiries/followups/?owner=rahul.sharma").json()
        self.assertEqual([e["customer_name"] for e in f["due_today"]], ["Rahul's"])
        # a salesperson passing someone else's username still only gets their own
        self.assertEqual(names(self.c.get("/api/enquiries/?owner=priya.nair")), ["Rahul's"])
        self.assertEqual(self.c.get("/api/enquiries/followups/?owner=priya.nair").json()["due_today"][0]["customer_name"], "Rahul's")
        # only staff are given the list of people
        self.assertEqual(self.c.get("/api/enquiries/meta/").json()["salespeople"], [])
        self.assertEqual([p["username"] for p in hc.get("/api/enquiries/meta/").json()["salespeople"]], ["priya.nair", "rahul.sharma"])


class EnquiryRuleTests(Base):
    def test_create_sets_branch_and_logs_event(self):
        r = self.post("/api/enquiries/", payload())
        self.assertEqual(r.status_code, 201, r.content)
        e = Enquiry.objects.get()
        self.assertEqual((e.branch, e.origin, e.stage), ("Mumbai", "BOM", "New"))
        self.assertEqual(e.events.get().by, self.rahul)

    def test_validation_rules(self):
        cases = {
            "origin": payload(origin="INNSA"),
            "destination": payload(destination="BOM"),
            "volume_unit": payload(mode="Sea", origin="INNSA", destination="USNYC", volume_unit="kg"),
            "follow_up_date": payload(follow_up_date=(timezone.localdate() - timedelta(days=1)).isoformat()),
            "contact_phone": payload(contact_phone="", contact_email=""),
        }
        for field, body in cases.items():
            r = self.post("/api/enquiries/", body)
            self.assertEqual(r.status_code, 400, field)
            self.assertIn(field, r.json(), field)

    def test_stage_rules(self):
        e = self.post("/api/enquiries/", payload()).json()
        url = f"/api/enquiries/{e['id']}/transition/"
        self.assertEqual(self.post(url, {"to_stage": "Won"}).status_code, 400)
        self.assertEqual(self.post(url, {"to_stage": "Quoted"}).status_code, 400)
        fu = (timezone.localdate() + timedelta(days=3)).isoformat()
        r = self.post(url, {"to_stage": "Quoted", "follow_up_date": fu, "quoted_amount_inr": "125000"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.post(url, {"to_stage": "Lost"}).status_code, 400)
        r = self.post(url, {"to_stage": "Lost", "lost_reason": "Price"})
        self.assertEqual(r.json()["stage"], "Lost")
        self.assertEqual(len(r.json()["events"]), 3)

    def test_followup_buckets_exclude_closed(self):
        t = timezone.localdate()
        base = dict(owner=self.rahul, customer_name="X", contact_name="Y", contact_phone="1",
                    mode="Air", origin="BOM", destination="DXB", volume_value=1, volume_unit="kg")
        Enquiry.objects.create(**base, follow_up_date=t - timedelta(days=2))
        Enquiry.objects.create(**base, follow_up_date=t)
        Enquiry.objects.create(**base, follow_up_date=t + timedelta(days=3))
        Enquiry.objects.create(**base, follow_up_date=t - timedelta(days=5), stage="Won")
        f = self.c.get("/api/enquiries/followups/").json()
        self.assertEqual((len(f["overdue"]), len(f["due_today"]), len(f["upcoming"])), (1, 1, 1))
        self.assertEqual(f["overdue"][0]["days_overdue"], 2)

    def test_today_is_indian_date_not_utc(self):
        fake_now = datetime(2026, 12, 30, 20, 0, tzinfo=dt_tz.utc)  # 01:30 IST on 31 Dec
        with mock.patch("django.utils.timezone.now", return_value=fake_now):
            self.assertEqual(self.c.get("/api/enquiries/followups/").json()["today"], "2026-12-31")

    def test_no_delete_endpoint(self):
        e = self.post("/api/enquiries/", payload()).json()
        self.assertEqual(self.c.delete(f"/api/enquiries/{e['id']}/").status_code, 405)


class SeedTests(TestCase):
    def test_seed_creates_accounts_and_enquiries_without_repo_passwords(self):
        with mock.patch.dict(os.environ, {"DEMO_PASSWORD": PW}):
            call_command("seed_demo", verbosity=0)
        self.assertEqual(User.objects.filter(is_staff=True).count(), 1)
        self.assertEqual(User.objects.count(), 25)
        self.assertTrue(Client().login(username="sneha.iyer", password=PW))
        c = Client(); c.force_login(User.objects.get(username="sneha.iyer"))
        f = c.get("/api/enquiries/followups/").json()
        self.assertTrue(f["overdue"])  # Sneha's demo enquiry is overdue
        call_command("seed_demo", "--if-empty", verbosity=0)  # idempotent
        self.assertEqual(Enquiry.objects.count(), 12)
