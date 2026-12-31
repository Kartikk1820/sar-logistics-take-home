# SAR Enquiry Tracker (Part C)

A small CRM app for salespeople to log and chase new enquiries. It is **a separate application** from the sales dashboard: its own code, its own database, its own login and its own URL. It lives in this repository (`enquiry-app/`) so the work is reviewed together, but nothing is shared at run time.

- **Live app:** https://kartik1820.pythonanywhere.com
- **Stack:** Angular 22 · Django 6 + Django REST Framework · PostgreSQL in production, SQLite locally
- **Login:** each salesperson signs in and sees **only their own enquiries**. A "sales head" account sees everyone's.

## What it does
- **Add an enquiry:** customer, contact, mode, direction, origin/destination, expected volume, follow-up date.
  - Port codes are validated by mode: 3-letter IATA for air, 5-letter UN/LOCODE for sea.
  - Volume units follow the mode: kg for air, TEU or CBM for sea.
  - The customer box suggests SAR's existing customers.
- **Stages:** New → Quoted → Won / Lost, with rules enforced on the server:
  - quoting requires the next chase date;
  - Lost requires a reason;
  - closed enquiries can be reopened;
  - every change is logged with who made it.
- **Follow-ups:** overdue, due today and next 7 days, using **India time** (the server runs on UTC, so a naive server would be a day behind between 00:00 and 05:30 IST; there is a test for it).
- **Persistence:** everything is stored in the database, so it survives restarts and is the same on any device.

## Run it locally
Needs Python 3.12+ and Node 22+. It runs alongside the dashboard (which uses ports 8000/4200).

```bash
# API  -> http://127.0.0.1:8001
cd enquiry-app/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo          # demo accounts + 12 demo enquiries (dates relative to today)
python manage.py runserver 8001
python manage.py test               # 17 tests

# App  -> http://localhost:4201
cd enquiry-app/frontend
npm install
npm start
```

**Demo accounts:** `firstname.lastname` for each of the 24 salespeople (for example `rahul.sharma`, `sneha.iyer`), and `sales.head` who sees everyone.
**Password:** it comes from the `DEMO_PASSWORD` environment variable. When you run locally without setting it, the accounts get the documented local-only password `demo-local-only`. In production there is no default: if `DEMO_PASSWORD` is not set, a random password is generated and printed once in the deploy log. No password is stored in the repository other than that local-only one.

## How login and access control work
| Concern | What the app does |
|---|---|
| Authentication | Username + password, checked by Django. The browser holds an **HttpOnly session cookie** (12 hours), never the password or a token it could leak to scripts. |
| Who owns an enquiry | `Enquiry.owner` is a foreign key to the signed-in user, **set by the server** from the session. A client that sends an owner in the request body is ignored (there is a test). |
| What a user can see | One function, `visible_to(user, owner)`, in `enquiries/views.py`, decides it: salespeople get their own enquiries, staff (the sales head) get all and can narrow to one salesperson with a picker. A salesperson who passes `?owner=someone-else` still gets only their own. Every query starts from it. |
| Someone else's enquiry | Returns **404, not 403**, for read, edit and stage change, so ids can't be probed. |
| Not signed in | Every API call returns **401**; the app sends you to the login page. |
| CSRF | Django's CSRF protection is on for every write, including login. Angular sends the token in `X-CSRFToken`. |
| Guessing passwords | Login is rate limited (10 attempts a minute per client) and gives **one** message for "no such user" and "wrong password". |
| Cookies | `Secure` and `SameSite=Lax` in production. |
| Accounts | Created by an admin (`/admin/`) or the `seed_demo` command. There is no public sign-up. |

## Deploy
**Live demo:** PythonAnywhere with SQLite. PythonAnywhere keeps its disk across restarts, so the SQLite file persists. Run `migrate`, `collectstatic --noinput` and `seed_demo` (with `DEMO_PASSWORD` set) once, and put the env vars below in the WSGI file. For real use I'd move to managed Postgres for backups and concurrent writes.

**Docker / Render (also supported):** `render.yaml` in the repository root creates this service (`sar-enquiries`) with its own Postgres database, next to the dashboard service. Set `DEMO_PASSWORD` on it before the first deploy so the demo accounts get a password you know and can put in your submission email. Any Docker host works too:

```bash
docker build -t sar-enquiries enquiry-app
docker run -p 8000:8000 -e DJANGO_SECRET_KEY=... -e DATABASE_URL=postgres://... -e DEMO_PASSWORD=... sar-enquiries
```

| Env var | Needed | Notes |
|---|---|---|
| `DJANGO_SECRET_KEY` | yes | long random string |
| `DATABASE_URL` | yes for persistence | Postgres URL; without it SQLite is used and is lost on redeploy |
| `DEMO_PASSWORD` | recommended | password for the demo logins |
| `DJANGO_ALLOWED_HOSTS` | only on hosts other than Render/Railway/Fly | comma-separated |

## What I'd do next (not built)
1. **Single sign-on** with SAR's company accounts (Microsoft Entra ID or Google Workspace) over OpenID Connect, so leavers lose access when IT disables them and there are no passwords to manage.
2. **More roles:** `branch_head` and `zonal_head` see their branch or zone. `visible_to(user)` is the only place that changes, and a test per role covers it.
3. **Postgres row-level security** keyed on the signed-in user, so even a future query that forgets the filter cannot leak another person's data.
4. **Reassign** a departing salesperson's open enquiries; link won enquiries to the jobs they became (from the dashboard's data) to report win rate by lane.
5. **Reminders** by email or WhatsApp for due follow-ups, and **AI enquiry capture**: paste an enquiry email, Claude fills the form, the salesperson confirms.

## Layout
```
enquiry-app/
  backend/accounts/     login, logout, "who am I", user profile (branch)
  backend/enquiries/    model, validation, stage rules, visibility (visible_to), follow-ups, demo seed, tests
  backend/data/         port codes, customer names, sales roster (copied from the dashboard's reference data)
  frontend/src/app/     login page, enquiries page, auth store + interceptor
```
