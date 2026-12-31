# SAR Group: Sales & Operations dashboard + enquiry tracker (two apps)

[![CI](https://github.com/Kartikk1820/sar-logistics-take-home/actions/workflows/ci.yml/badge.svg)](https://github.com/Kartikk1820/sar-logistics-take-home/actions/workflows/ci.yml)

A first version of the weekly sales and operations dashboard that SAR leadership can rely on, built on the branch shipments sheet after cleaning it, plus a small enquiry tracker (a slice of the CRM) that is a **separate app with its own login**.

- **Dashboard + data quality (Parts A and B):** https://kartik18201.pythonanywhere.com
- **Enquiry tracker (Part C), a separate app with login:** https://kartik1820.pythonanywhere.com · documented in [`enquiry-app/README.md`](enquiry-app/README.md)
- **Stack:** Angular 22 (frontend) · Django 6 + Django REST Framework (API) · SQLite (the live demo, on PythonAnywhere); Postgres is what I'd use in production
- **Try the enquiry tracker as:** `rahul.sharma` (a salesperson: sees only his own enquiries) or `sales.head` (sees everyone, can filter by salesperson). The password is in the submission email.
- **Dashboard app pages:** Dashboard (Part A) · Data quality report (Part B) · Definitions
- **Enquiry app pages:** Sign in · Enquiries (Part C)

> **The short version.** Summed as-is, the branch sheet says revenue **₹34.30 Cr** and gross profit **₹4.86 Cr (14.2%)**.
> After cleaning, the numbers are **₹35.75 Cr** and **₹5.46 Cr (15.3%)** across **1,385 live jobs**.
> So the raw sheet *understates* GP by about 12%. The two main reasons: USD and AED amounts were being added as if they were rupees, and five cost entries had an extra zero.

---

## 1. What's in the dashboard app

### Dashboard (Part A): for a zonal head with two minutes
Laid out in the order a zonal head needs answers:

1. **Five KPI cards:** revenue, gross profit, GP %, jobs, and average days from invoice to payment, all in INR.
   - When a single month is selected, each card shows the change against the previous month.
   - Each card has a one-line note so the number can't mislead. Examples: "₹3.27 Cr not yet invoiced"; "449 paid · ₹21.00 Cr open · ₹4.74 Cr over 60 days".
2. **What to raise in the meeting:** 4–6 plain-English points generated from the same numbers. They're built from templates (no LLM), so they can't state a wrong figure.
3. **Zones and branches:**
   - zone cards, each showing its GP% against the overall figure;
   - a *volume vs margin* bubble chart (each branch plotted by revenue against GP%);
   - a sortable branch table.
   - Clicking a zone or branch filters the whole page.
4. **Salesperson ranking:** ranked by gross profit or by revenue, with the other rank shown alongside.
5. **Needs attention (exceptions):**
   - unpaid > 60 days
   - delivered but not invoiced
   - negative margin (booked loss-makers flagged "re-quote before it ships")
   - a "status may be stale" watch list
   - data-entry issues (corrected amounts, invoice before booking, cancelled with amounts) are deliberately not here; they live in the data quality report

   Rows are sorted by money at stake. Each tab exports to CSV, and every row opens the job with its **raw sheet values next to the cleaned values** and the rules that fired.

**Filters:** month, zone, branch, salesperson, mode, direction.
- Branch options follow the selected zone, and salespeople follow the branch.
- Filters live in the URL, so a view like `/?zone=North&month=2026-11` can be bookmarked or sent to a branch head.

### Data quality report (Part B): in the app at `/data-quality`
- Generated from the cleaning pipeline's own issue log, so the report and the code can't disagree.
- Covers every issue with examples, how it was handled and why, and a before/after waterfall.
- Includes a **branch data-hygiene scorecard** and a **per-branch CSV of issues to send back**.
- Summary in [§4](#4-data-quality-report-summary).

### Enquiry tracker (Part C): a separate app
Not part of this app. It has its own code, database, login and URL, and is described in [`enquiry-app/README.md`](enquiry-app/README.md): add enquiries, New → Quoted → Won/Lost with server-side rules, overdue and due-today lists in India time, persistence in Postgres, and sign-in so each salesperson sees only their own enquiries.

---

## 2. Run it locally

```bash
# Backend (Python 3.12+)
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py load_shipments      # cleans data/raw/shipments.xlsx and loads jobs + issue log
python manage.py runserver           # API on http://127.0.0.1:8000/api/
python manage.py test                # 29 tests

# Frontend (Node 22+)
cd frontend
npm install
npm start                            # http://localhost:4200, proxies /api to :8000

# The enquiry tracker is a separate app: see enquiry-app/README.md (API on :8001, app on :4201)

# Independent cross-check of the numbers (needs pandas)
pip install -r analysis/requirements.txt
python analysis/reference_check.py   # writes analysis/reference_totals.json
```

### Deploy
**How the live demo is deployed:** PythonAnywhere, one web app per application (two free accounts). Django serves both the API and the built Angular app (WhiteNoise), so each app is a single URL with no CORS. Steps: clone the repo, `pip install -r requirements.txt` in a virtualenv, upload the Angular build to `frontend/dist/frontend/browser/` (PythonAnywhere has no Node build step), run `migrate` + `load_shipments` (dashboard) or `migrate` + `seed_demo` (enquiry app), and set the env vars below in the WSGI file.

The repo also has Docker and Render configuration for a container host:
- **Render:** New → Blueprint → this repo. `render.yaml` creates both services. The enquiry service also gets its own Postgres database.
- **This app on any Docker host** (Railway, Fly, a VM):

  ```bash
  docker build -t sar-sales-ops .
  docker run -p 8000:8000 -e DJANGO_SECRET_KEY=... sar-sales-ops
  ```
  The enquiry app builds from `enquiry-app/` (see its README).

| Env var | Needed | Notes |
|---|---|---|
| `DJANGO_SECRET_KEY` | yes | any long random string |
| `DATABASE_URL` | no | This app needs no persistent database: it rebuilds its cleaned data from the shipped spreadsheet on every start, so SQLite is fine. |
| `DJANGO_ALLOWED_HOSTS` | only on hosts other than Render/Railway/Fly | comma-separated hostnames; those three are detected automatically |
| `DJANGO_DEBUG` | no | `false` is set in the image |
| `DJANGO_SERVE_FRONTEND` | no | defaults to the opposite of `DJANGO_DEBUG`: in production Django serves the Angular build; in local development it is API-only and the app runs on :4200 |

On every start the container:
1. runs migrations;
2. **rebuilds the cleaned data from the raw sheet**.

---

## 3. Key decisions and trade-offs

| Decision | Why | Trade-off / how to change |
|---|---|---|
| **Clean once, in a tested Python pipeline** (`backend/shipments/pipeline/`); store cleaned jobs plus an issue log | The dashboard only ever reads clean data, and every correction is traceable to a rule | Re-run `load_shipments` when the sheet changes. Next step: a weekly upload screen using the same rules. |
| **A second, independent implementation in pandas** (`analysis/reference_check.py`); tests require the app's totals to match it within ₹1 | "Correct numbers" is the whole brief. Two implementations agreeing is much stronger evidence than one. | They currently agree to within 1 paisa. CI re-runs the pandas version from the raw sheet on every push and fails if its totals drift. |
| **Month = booking month** | Every job has a booking date; many have no invoice yet | Finance may prefer invoice month: a one-line change (`MONTH_BASIS` in `shipments/config.py` plus the filter field). |
| **Revenue includes non-cancelled jobs not yet invoiced** | It's booked business, and leaving it out would hide November | The KPI card says how much is uninvoiced (₹3.27 Cr). |
| **Cancelled jobs excluded** from revenue, GP and jobs | A cancelled job isn't revenue; 10 still carried amounts | Shown as a count and share on the Jobs card. |
| **10× typos corrected (÷10), not dropped** | The job happened. The other side of the row and the margin distribution show which field is wrong. | Every correction is flagged "confirm with branch" in the app and in the send-back CSV. |
| **FX: monthly average USD/INR for the booking month; AED via the fixed 3.6725 peg** | No rates were provided; the brief wants everything in INR | ±₹1 on USD/INR moves total revenue by only about ₹3.5 L. In production, use the rate printed on each invoice. |
| **As-of date = the latest date in the data (15 Dec 2026)**, not today | Ageing against today would count payments made after the extract as unpaid: 314 overdue instead of 175 | Computed from the data, so it moves when new data is loaded. |
| **Days-to-pay averages paid invoices only** | That's the definition asked for | On its own it flatters collections (800 of 1,249 invoices are still open), so open and overdue amounts are always shown next to it. |
| **Exceptions ignore the month filter** | They're a to-do list as of today. Filtering to November would hide almost every overdue invoice. | Labelled on screen. |
| **Server-side aggregation (Django ORM)** for the dashboard | One source of truth for definitions, and easy to test | At 1,500 rows any approach is fast. At 100k+ rows we'd add DB indexes or materialised aggregates. |
| **Django serves the Angular build** (one deploy per app) | One URL, one deploy, no CORS | The frontend can still be hosted separately later if needed. |

Thresholds (60 days overdue, stale-status days, margin bands for typo detection) all live in `backend/shipments/config.py`.

---

## 4. Data quality report (summary)

The full report, with example rows for every issue, is in the app at **/data-quality**.

**Every row gets one of four verdicts** (each job takes the hardest tier of any issue on it; the app shows it on the Data quality page, in the job drawer and in the send-back CSV):

| Question | Verdict | Jobs | Share of revenue | Issues in it |
|---|---|---|---|---|
| 1. Is the data correct? | **Correct** | 452 | 27.2% | none |
| 2. Not correct: can we correct it directly? | **Fixed by us** | 911 | 64.3% | duplicates, Excel day/month swap, USD/AED conversion, salesperson spelling, wrong zone |
| 3. Can it be corrected with input from the organisation? | **Needs your input** | 109 | 7.3% | ambiguous dates, 10× amounts, invoice before booking |
| 4. No authority to correct it | **Not ours to change** | 28 | 1.1% | cancelled jobs with amounts, delivered but not invoiced |

The mapping lives in `backend/shipments/pipeline/rules.py` (`tier` on each rule), so changing a decision is a one-word edit. Rules for cases not present in this sheet (unknown salesperson or branch, payment before invoice, implausible margin, job-number conflict) are already classified, so they get a verdict the moment they occur. "Needs your input" rows are already in the dashboard numbers as provisional values; the 7.3% is how much revenue moves if a branch says our assumption was wrong.

**Headline numbers, before and after cleaning**

| | Raw sheet, summed as-is | After cleaning | Change |
|---|---:|---:|---:|
| Revenue | ₹34.30 Cr | **₹35.75 Cr** | +₹1.46 Cr |
| Gross profit | ₹4.86 Cr | **₹5.46 Cr** | +₹60.5 L (+12.45%) |
| GP % | 14.16% | **15.28%** | +1.11 pts |
| Rows / jobs | 1,530 rows | **1,385 live jobs** | 30 duplicates removed, 115 cancelled excluded |

**Where the revenue change comes from**, step by step:

| Step | Revenue change |
|---|---:|
| Remove 30 duplicate rows | −₹77.0 L |
| Convert USD/AED to ₹ | **+₹3.26 Cr** |
| Correct 9 entries typed 10× too large | −₹80.1 L (GP **+₹26.4 L**, because ₹1.06 Cr of fake cost is removed) |
| Exclude cancelled jobs | −₹23.5 L |

**Every issue found, and how it was handled**

| # | Issue | Count | Example | Handling | Why |
|---|---|---:|---|---|---|
| 1 | Exact duplicate rows | 30 | SAR26825 appears twice | **Excluded** (first kept) | All 16 fields identical |
| 2 | Dates with day and month swapped by Excel | 1,171 cells (booking 526, invoice 461, payment 184) | SAR27047 booking cell reads **11 Mar 2026**; the true date is **3 Nov 2026** | **Fixed** | See note A below |
| 3 | Booking dates readable both ways | 93 | Cell shows 10 Nov: could be 10 Nov or 11 Oct | **Flagged** (low confidence) | See note B below |
| 4 | USD and AED amounts | 120 (68 USD, 52 AED) | SAR27127: AED 17,631.86 | **Fixed:** converted to ₹ | Brief wants INR; magnitudes confirm these are real foreign amounts |
| 5 | Revenue or cost typed 10× too large | 9 (4 revenue, 5 cost) | SAR27487 revenue ₹54,45,100 against cost ₹4,92,510 (91% margin); SAR27266 cost ₹14,00,000 against revenue ₹1,64,470 (−751%) | **Fixed** (÷10) and **flagged** to confirm | Typical margins are 6–25%. After ÷10, all nine land at 6–24%. |
| 6 | Cancelled jobs carrying amounts | 10 | SAR26178 Chennai, ₹4.33 L | **Excluded** | Not revenue; none were invoiced |
| 7 | Salesperson spelled several ways | 34 rows | `RAHUL SHARMA`, `Rahul  Sharma` (two spaces), `Rahul S`, `priya nair`, `Priya N` | **Fixed:** mapped to the roster | All variants are in Mumbai, which has exactly these two salespeople. Without the fix, Priya Nair ranks #22 instead of #16. |
| 8 | Pune tagged North instead of West | 6 | SAR26851 | **Fixed:** zone taken from the branch master | Pune is West in the other 132 rows |
| 9 | Invoice dated before booking | 7 | SAR27312: booked 22 Oct, invoiced 17 Oct (both unambiguous) | **Flagged** | Can't tell which date is wrong; amounts unaffected |
| 10 | Delivered but never invoiced | 18 (₹41.1 L) | SAR26291 Jaipur, ₹3.74 L | **Flagged** (also an exception) | Unbilled revenue |

**Note A (issue 2):** every text date has a day of 13–31, and every Excel date cell in the invoice and payment columns has a "day" of 9–12, which are the true months Sep–Dec. Read naively, the data spans 12 months instead of 3, and average days-to-pay comes out as **14.3 instead of 42.7**, with 146 payments apparently made before their invoice.

**Note B (issue 3):** swapped is the dominant pattern, so these dates are read as swapped, *unless* the swapped date would fall after the job's invoice date. That exception applied to 3 dates.

**Checked and found clean:** job-number format; branch names; mode and direction values; port codes match mode (IATA for air, UN/LOCODE for sea, zero mismatches); direction matches the Indian leg; customer names (80, no variants); no negative amounts.

**Observations:**
- The brief calls salesperson the "owner of the customer", but every one of the 80 customers is booked by several salespeople across branches. We treat salesperson as the *job* owner; a real CRM needs an explicit account owner.
- 115 jobs are still "Booked" up to 104 days after booking, and 231 "In transit" up to 105 days. These may be stale statuses. They're shown as a watch list, because the thresholds need ops sign-off.

**What to send back to the branches** (one CSV per branch from the report page):

| Issue | Who | Ask |
|---|---|---|
| Salesperson names | Mumbai | Pick from a roster dropdown instead of typing |
| Zone tag | Pune | Derive zone from the branch; never type it |
| Day/month swap | All branches | Use date pickers or YYYY-MM-DD; stop opening the CSV in Excel before sending |
| 10× corrections | Bengaluru 3, Chennai 2, Delhi 2, Jaipur 1, Guwahati 1 | Confirm the correct amount; add an entry check when GP% is outside −30%…+50% |
| Invoice before booking | Kolkata 2, Kochi 2, Pune, Ludhiana, Chennai | Confirm both dates |
| Delivered, not invoiced (18 jobs, ₹41 L) | 9 branches | Raise the invoices |
| Cancelled jobs carrying amounts | 10 jobs | Confirm cancellation and zero the amounts |
| Duplicate rows | All branches | Make job_no a unique key |

**Not sent back:** currency conversion (a central finance rule) and loss-making jobs (a commercial issue for sales leadership; listed on the dashboard).

**What the clean data says** (useful talking points):
- **Cash is the story.** ₹21.0 Cr is invoiced but unpaid, and **₹4.74 Cr is more than 60 days old**. It's spread across 73 customers, so it's a collections-process problem, not one bad account.
- **18 delivered jobs (₹41.1 L) were never invoiced.** That's the cheapest money to recover.
- **Margins:** South (15.8%) and East (15.7%) are ahead of West (14.9%) and North (14.8%).
  - Jaipur is the lowest branch at 13.9%, and has 4 of the 15 loss-making jobs.
  - Chennai is the best at 16.9%.
- **One booked job (SAR27033, Pune) is priced at −27.5%** and can be re-quoted before it ships.
- **Top salesperson by GP:** Vikas Gupta (Ahmedabad), ₹32.3 L.

---

## 5. Part C: a separate app, with login built

I built the enquiry tracker as **its own small application** (`enquiry-app/`) instead of a page of the dashboard. A CRM has different users (salespeople, not zonal heads), different data (written all day, not rebuilt from a sheet), different security needs and a different release cycle, so it should not share a database or a deploy with the analytics dashboard.

- **Persistence:** Postgres in production (managed Postgres on Render, Neon or Supabase, or AWS RDS at SAR's scale), SQLite locally. No delete endpoint: enquiries are closed as Won or Lost, never erased, and every stage change is logged with who made it.
- **Login (built):** session login with an HttpOnly cookie and CSRF protection. Each enquiry's owner is the signed-in user, set by the server. One function, `visible_to(user)`, decides who sees what; someone else's enquiry is a 404. Login is rate limited. Details and tests are in [`enquiry-app/README.md`](enquiry-app/README.md).
- **Next for login:** single sign-on with SAR's company accounts (Microsoft Entra ID or Google Workspace) via OpenID Connect, branch-head and zonal-head roles, and Postgres row-level security as a second line of defence.
- **Trade-off:** two apps means two URLs, two deployments and some reference data (port codes, customer names, sales roster) copied into the enquiry app. In production the customer list would come from the CRM itself and the dashboard would read won enquiries from it.

---

## 6. What I'd do with another week
1. **Weekly upload with instant feedback.** A branch uploads its sheet, the same rules run, and it gets its issue list back before the data reaches the dashboard. This fixes data at the source, which is the real cure for "nobody trusts the numbers".
2. **Single sign-on and roles** across both apps, with the dashboard defaulting to the user's zone.
3. **AI enquiry capture.** Paste an enquiry email or WhatsApp message, Claude pulls out customer, lane, mode and volume into the form, and the salesperson confirms. Nothing is saved without a human.
4. **Receivables view:** ageing by customer, DSO trend, and credit-limit flags. This is where the cash risk is.
5. **CRM ↔ jobs link:** connect won enquiries to the jobs they became, then report win rate by lane and mode, quote-to-win time, and analytics on why enquiries are lost. Also email or WhatsApp reminders for due follow-ups.
6. **Real FX:** store the rate used on each invoice, or pull official reference rates automatically.
7. **End-to-end tests:** Playwright runs of the key journeys (filter the dashboard, export a send-back CSV, sign in and move an enquiry to Won) added to the CI that already runs both test suites, both builds and the pandas cross-check.

---

## 7. A note on the commit history
I worked locally and committed in one sitting at the end, split into logical commits (analysis → cleaning pipeline → API → dashboard → data quality → enquiry app → deploy → docs). So the timestamps are the same, but the order reflects how it was built. `PLAN.md` and `AI_LOG.md` record the process and the corrections along the way. Changes from here on are committed as they happen.

---

## 8. Repository map
```
backend/
  data/raw/shipments.xlsx          original sheet (never modified)
  data/reference/*.json            branch→zone master, sales roster + aliases, FX rates, port names
  shipments/pipeline/              cleaning rules (core.py), date handling (dates.py), rule catalogue (rules.py)
  shipments/services.py            every metric definition and aggregation
  shipments/config.py              thresholds in one place
  shipments/tests.py               pipeline, reconciliation and API tests
frontend/src/app/
  pages/dashboard/                 KPI cards, filters, charts, rankings, exceptions, job drawer
  pages/data-quality/              Part B report
  core/                            API models, Indian number formatting
analysis/
  exploration/                     the first-pass profiling scripts
  reference_check.py               independent pandas implementation → reference_totals.json
enquiry-app/                       Part C: separate app with login (own backend, frontend, database, Dockerfile)
  backend/                           accounts/ (login) + enquiries/ (model, rules, visible_to, tests)
  frontend/                          login page + enquiries page
PLAN.md                            the original analysis and build plan
AI_LOG.md                          prompts, and where the AI was wrong
```
