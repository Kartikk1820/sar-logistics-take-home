# SAR Group: AI Product Engineer Intern take-home, build plan

> **Update after building (read this first).** This plan was written before any code. What changed:
> - **Stack:** Angular 22 + Django 6 (chosen by me), not Next.js.
> - **Ambiguous dates:** 93, not 147. The extra 54 were dates like 10/10, which read the same either way.
> - **FX:** monthly averages of 95.45 / 95.55 / 93.67 USD/INR (x-rates.com), so final revenue is ₹35.75 Cr and GP ₹5.46 Cr.
>
> See README.md for what was actually built and AI_LOG.md for where the AI was wrong.
>
> **Later change:** Part C (enquiry tracker) was moved out into a separate app, `enquiry-app/`, with its own login, database and deploy, so the "Viewing as" demo switch described below no longer exists; real per-user login replaced it. See `enquiry-app/README.md`.

> Status: **plan only, nothing built yet.** All numbers below come from profiling the actual file
> (`analysis/exploration/*.py`). Revenue figures that involve USD/AED use *provisional* FX rates
> (see §2.3) and will be re-verified by the real pipeline in Phase 1.

---

## 0. TL;DR

**What we ship:** one deployed web app with three parts:

| Part | What | Priority |
|---|---|---|
| A | Sales and operations dashboard for a zonal head with 2 minutes | Must |
| B | Data quality report, as a page **inside the app**, generated from the cleaning code | Must |
| C | Enquiry tracker (a CRM slice) with real persistence | Should (cut first if late) |

**The one idea that should run through everything:** the brief's real problem is *"nobody fully trusts the numbers."*
So the product's main feature is **trust**, not charts:
- every number on screen can be traced to a written definition and a tested cleaning rule;
- the app shows what was corrected and why;
- data problems are routed back to the branch that caused them.

**What the data actually says (preliminary):**

| | Raw sheet, summed naively | After cleaning | Change |
|---|---|---|---|
| Revenue | ₹34.30 Cr | **₹35.75 Cr** | +₹1.45 Cr (+4.2%) |
| Gross profit | ₹4.86 Cr | **₹5.46 Cr** | +₹0.60 Cr (+12.3%) |
| GP % | 14.16% | **15.28%** | +1.1 pts |
| Jobs | 1,530 rows | **1,385 live jobs** (+115 cancelled) | |

The naive spreadsheet *understates* GP by about 12%. The biggest causes are USD/AED amounts summed as if they were rupees, and five cost entries typed 10× too large.

**Stack (recommended):**
- Next.js (App Router) + TypeScript + Tailwind + shadcn/ui + Recharts, on Vercel.
- The cleaning pipeline is written in TypeScript with Vitest tests, and is reconciled against an independent pandas script.
- Enquiries are stored in managed Postgres.

---

## 1. Understanding SAR and the real problem

### 1.1 The company (from sarlogisolutions.com and public listings)
- **SAR Transport Systems Pvt Ltd** (brand: SAR Logistics / SAR Group), HQ at Goldcrest Business Park, Ghatkopar, Mumbai. Over 20 years in business.
- **Services:** ocean freight, air freight, road transport, ISO tanks, warehousing (about 1M sq ft owned), 3PL, customs broking, insurance, break-bulk.
- **Positioning:**
  - "Top 5 forwarders on the India–US trade lane."
  - "Top 5 agents for all major airlines," with 50+ airlines in its network.
  - "Trusted by 5000+ companies."
- **Offices:** India (14 locations), USA (6), plus Canada, Indonesia, Thailand, Singapore and UAE.
- **Accreditations and networks:** IATA, AEO, FIATA, ITCO, FMC, C-TPAT; WCA, WCA Pharma, OLN, NAP, MarcoPolo, GKF.
- **Industries:** automobile, manufacturing, chemicals, perishables, pharma (also textiles, FMCG, solar and others).
- **Values:** "Customer Obsession", "Speed Matters", "Build Strong Relationships".
- The site mentions no CRM, analytics or customer portal. This internship ("Strategy & Data") looks like the start of their internal data and tools effort, and **v1 is what we're building.**

### 1.2 How a forwarder makes (and loses) money, and what that means for the product
| Business reality | Implication for the dashboard |
|---|---|
| A forwarder earns the **spread** between what it bills the customer and what it pays the airline, shipping line or trucker. GP (not revenue) is the real top line. GP% here is about 15%. | Lead with **GP and GP%**, not only revenue. A single loss-making job, or one 10× typo, can reorder branch rankings. |
| Forwarders often pay carriers before customers pay them (30–60 day credit). **Cash is the main risk.** | Receivables matter as much as sales: days-to-collect, **open invoices by age**, and overdue >60 days come first in Exceptions. |
| "Delivered but not invoiced" means the service was performed and never billed. | That's **revenue leakage**, and it's the cheapest money to recover. Make it a top exception with a ₹ figure. |
| Gulf and US trade lanes are billed in USD/AED (DXB, AEJEA = Jebel Ali). | Currency must be converted with one documented rule, or the totals are wrong. |
| Leadership in India reads money in **lakhs and crores**. | Format as ₹35.75 Cr and ₹41.1 L, using en-IN digit grouping, never "$" style millions. |
| Sales runs on enquiry → quote → **follow-up** → win or lose, mostly over email, phone and WhatsApp. | Part C is about **follow-up discipline**: what's overdue today. Volume units depend on mode (kg for air, TEU/CBM for sea). |

### 1.3 The users and the questions they need answered
**Primary user:** a zonal head with 2 minutes before the weekly review. The dashboard must answer, in this order:
1. **How did my zone do?** Revenue, GP, GP%, jobs: better or worse than last month and than the other zones?
2. **Which branch is dragging or leading, and is it volume or margin?**
3. **Who in sales is performing, and who isn't?**
4. **What do I need to chase this week?** Money stuck >60 days, unbilled deliveries, loss-making jobs (including ones not yet shipped).
5. **Can I trust these numbers?** As-of date, what was corrected, and what's still doubtful.

**Secondary users:** salespeople (Part C); branch heads, who receive the data-quality issues to fix at source.

---

## 2. Data analysis findings

### 2.1 Profile
- 1,530 rows × 16 columns, one sheet (`shipments`). The brief says `shipments.csv`, but we got an `.xlsx`. **This matters:** the dates were damaged by an Excel round-trip (§2.2, issue 2).
- 1,500 unique jobs (`SAR26000`–`SAR27499`, no gaps). Bookings run 1 Sep – 30 Nov 2026 (530 / 490 / 480 per month).
- 4 zones, 12 branches (3 per zone), 24 salespeople (exactly 2 per branch), 80 customers.
- **Clean columns (verified, so we can say so in the report):**
  - job_no format;
  - branch names;
  - mode and direction values;
  - port codes match mode (IATA 3-letter for Air, UN/LOCODE 5-letter for Sea, 0 mismatches);
  - direction matches the Indian leg (every Export starts in India, every Import ends in India);
  - customer names (no variants);
  - no negative amounts.

### 2.2 Issue catalogue (this becomes the Part B report)

| # | Issue | Count | Examples | Handling | Why | Impact |
|---|---|---|---|---|---|---|
| 1 | **Exact duplicate rows** | 30 rows | SAR26825, SAR27221, SAR26484 | **Fixed** (drop) | Identical in all 16 fields, so a clear double count | −₹0.77 Cr revenue, −30 jobs |
| 2 | **Day and month swapped by Excel.** The original dd/mm/yyyy text, opened in a US-locale Excel, became real dates with day and month swapped wherever day ≤ 12. Dates with day ≥ 13 stayed as text. | booking 590 (+54 already correct), invoice 517, payment 214 | SAR27047: booking cell reads **11 Mar 2026**, true date **3 Nov 2026** | **Fixed** by re-interpreting. 147 booking dates are ambiguous (valid either way); the rule is below. | Evidence: every text date has day 13–31, and every Excel-date in invoice/payment has its "day" in 9–12 (the real months Sep–Dec) | Read naively, 436 jobs fall in months outside the data (Jan–Aug, Dec), and **average days-to-pay comes out as 14.3 instead of 42.7**, with 146 negative durations (as low as −333 days) |
| 3 | **Mixed currency** | 68 USD + 52 AED jobs (8% of jobs, 9.3% of revenue) | SAR27341 USD 6,098.92; SAR27127 AED 17,631.86 | **Fixed:** converted to INR at the monthly average reference rate for the booking month. AED is derived from USD via the 3.6725 peg. | Brief says "all in INR". The magnitudes confirm these are real foreign-currency amounts. | **+₹3.26 Cr** revenue, the largest single correction. Sensitivity: ±₹1 on USD/INR moves total revenue by only about ±₹3.5 L. *Which* rate barely matters; converting at all matters a lot. |
| 4 | **10× entry errors (extra zero)** | 9 jobs: 4 revenue, 5 cost | Revenue: SAR27487 Chennai ₹54.45 L against cost ₹4.93 L (GP% 91%). Cost: SAR27266 Jaipur cost ₹14.0 L against revenue ₹1.64 L (GP% −751%). | **Fixed** (÷10 on the bad field) **and flagged** "corrected, confirm with branch" | Each one sits far outside the margin band (5th–95th percentile of all jobs: 6%–25%). After ÷10 **all nine land at 6%–24%**. Two-sided evidence. | −₹0.80 Cr fake revenue and −₹1.06 Cr fake cost removed, so **GP +₹0.27 Cr** |
| 5 | **Cancelled jobs carrying amounts** | 10 of 115 cancelled (none invoiced) | SAR26655 Mumbai ₹2.91 L; SAR26178 Chennai ₹4.33 L | **Excluded:** all cancelled jobs are left out of financial KPIs and reported separately as a cancellation rate | A cancelled job isn't revenue | −₹0.24 Cr revenue |
| 6 | **Salesperson name variants** | 34 rows | `rahul sharma`, `RAHUL SHARMA`, `Rahul  Sharma` (double space), `Rahul S`, `priya nair`, `Priya N` | **Fixed:** mapped to a roster with an alias table | Every variant is in Mumbai, which has exactly these two salespeople, so the mapping is confirmed | No change to totals. **Priya Nair's rank moves from #22 to #16** once her rows are merged; without this, the ranking is unfair to real people. |
| 7 | **Branch–zone mismatch** | 6 jobs | SAR26851, SAR26002, SAR27464: Pune tagged **North** | **Fixed:** zone derived from a branch master | Pune is West in the other 132 rows | ₹13.8 L moves from North to West |
| 8 | **Invoice dated before booking** | 7 jobs | SAR27312 Kochi: booked 22/10, invoiced 17/10 (both unambiguous text dates) | **Flagged** and kept in totals | We can't tell which date is wrong; the amounts are fine | None on totals; affects month attribution |
| 9 | **Delivered but not invoiced** | 18 jobs | SAR26291 Jaipur ₹3.74 L; Bengaluru has 4 | **Flagged** as an operational exception | Revenue leakage, or the invoice was never recorded | **₹41.1 L unbilled** |

**Date-ambiguity rule (issue 2), written so a reviewer can check it:**
- Swapped is the dominant pattern (590 swapped against 54 already correct).
- So read an Excel-date with day ≤ 12 as swapped, **unless** the swapped date falls outside the booking window (Sep–Nov), or falls after that job's invoice date while the as-is reading doesn't.
- 5 of the 147 ambiguous rows resolve to as-is. All 147 are tagged low-confidence in the issue log.

**Business exceptions** (not data errors; they go in the Exceptions view, not the DQ report):
- **15 genuinely loss-making jobs** (−5% to −28%, total −₹7 L GP). One of them is still **Booked**: SAR27033 Pune at −27.5% can be re-quoted *before it ships*.
- **Unpaid > 60 days:** 175 invoices, **₹4.74 Cr**.

**Observations and caveats** (go in the report to show judgement):
- **Ownership is unclear.** The brief says "salesperson = owner of the customer", but all 80 customers are booked by several salespeople (up to 20) across branches. We therefore treat salesperson as the *job* owner. This matters for Part C: the CRM needs an explicit account-owner field.
- **Payment coverage is thin.** Only 449 of 1,249 invoices are paid. Average days-to-pay is computed on *paid* invoices only, which **flatters collections**, so we always show the open-invoice aging next to it: 0–30d: 353, 31–60d: 272, 61–90d: 156, 90+d: 19; ₹21.0 Cr open in total.
- **As-of date.** The last recorded invoice and payment are both on **15 Dec 2026**, so that's the data snapshot. Ageing against today's date (29 Dec) would show 314 invoices overdue instead of 175, because payments made after the extract aren't in the file. Rule: **as-of = latest date in the data**, shown in the header and computed from the data, not hard-coded.
- **Possibly stale statuses.** 115 jobs are still "Booked" 15–104 days after booking, and 231 "In transit" up to 105 days. These may be status updates nobody entered. Shown as a low-priority "watch" list, because the thresholds need ops input.

### 2.3 FX rates (provisional; must be verified in Phase 1)
- Source to use: FBIL/RBI USD/INR reference rate, averaged for each month.
- Market data found so far: end-Sep ≈ 95.98; 9 Oct 96.76; 30 Oct 94.93; 12 Nov 93.77; 19 Nov 93.35.
- Working values: **Sep 95.8, Oct 95.2, Nov 93.5**. AED/INR = USD/INR ÷ 3.6725.
- Stored once in `data/reference/fx-rates.json`, with source URL and retrieval date.
- In production, we'd use the actual rate on each invoice from the ERP (the rate used for the GST invoice).

### 2.4 Preliminary insights (what the zonal head would actually see)
- **Zones are close on revenue** (₹8.7–9.4 Cr). **South and East lead on margin** (15.8% / 15.7%) against West and North (14.9% / 14.8%).
- **Branches:**
  - Jaipur has the lowest GP% (13.9%) and four of the 15 loss-making jobs.
  - Chennai (16.8%) and Bhubaneswar (16.4%) are the best.
  - Ahmedabad is the biggest by revenue (₹3.48 Cr) but below average on margin (14.3%).
- **Top salespeople by GP:**
  1. Vikas Gupta (Ahmedabad, ₹32.3 L)
  2. Nikhil Malhotra (Bhubaneswar, ₹29.4 L)
  3. Meera Pillai (Chennai, ₹28.2 L)
- **Cash:** ₹21.0 Cr is open on invoices, and ₹4.74 Cr of it is more than 60 days old. This is the number to raise in the meeting.
- **Mix:** Sea is 76% of revenue; Air and Sea margins are almost the same (about 15%).

---

## 3. Product design

### 3.1 Information architecture
```
/                 Dashboard (Part A): one scrolling page, ordered by the 5 questions
/data-quality     Data quality report (Part B), generated from the pipeline output
/enquiries        Enquiry tracker (Part C)
/definitions      Metric dictionary and methodology (also linked from every KPI tooltip)
```
**Global header:** SAR navy and teal palette, plus a **trust strip**:
> Data as of **15 Dec 2026** · 1,500 jobs · 9 amounts corrected · 35 jobs flagged · FX: FBIL monthly avg · [See data quality →]

### 3.2 Dashboard (Part A), section by section
**Filters bar** (sticky):
- Fields: Month, Zone, Branch, Salesperson, Mode, Direction.
- Branch is filtered by Zone, and Salesperson by Branch.
- Filters are stored in the **URL** (`?zone=West&month=2026-11`), so a filtered view can be bookmarked or sent to a branch head.
- Active filters show as chips, with a Reset button.
- *Month = booking month* (every job has one; 251 have no invoice). This is a documented decision.

**① KPI cards** (5, exactly as asked). Each shows a Δ vs the previous month when one month is selected, plus a one-line note so the number can't mislead:
| Card | Main | Note line |
|---|---|---|
| Revenue | ₹35.75 Cr | "₹3.27 Cr not yet invoiced" |
| Gross profit | ₹5.46 Cr | Δ vs prev month |
| GP % | 15.3% | **weighted** (ΣGP/ΣRevenue), not an average of job % |
| Jobs | 1,385 | "+115 cancelled (7.7%)" |
| Avg days, invoice → payment | 42.7 | "449 paid · ₹21.0 Cr open · ₹4.74 Cr > 60d" |

**② "What to raise in the meeting"**: 3–5 **deterministic, template-generated** bullets computed from the filtered data (no LLM, so they're always correct). For example:
- "Jaipur has the lowest GP% in North: 13.9% vs zone 14.8%."
- "₹4.74 Cr unpaid for 60+ days; the top 5 customers hold X%."
- "18 delivered jobs (₹41 L) have no invoice."
- "1 booked job is loss-making: re-quote before it ships."

**③ Zone and branch view**:
- **Zone cards:** revenue, GP, GP%, jobs, overdue ₹. Δ vs company average is coloured.
- **Branch quadrant scatter:**
  - x = revenue, y = GP%, bubble size = jobs;
  - reference lines at the company averages;
  - this single chart answers "volume or margin?".
- **Sortable branch table** with inline bars.
- Clicking a zone or branch sets the filter.

**④ Salesperson view**:
- Ranked table with a Revenue / GP toggle.
- Columns: rank, name, branch, revenue, GP, GP%, jobs, average job value, overdue ₹.
- Top 3 and bottom 3 are highlighted.

**⑤ Exceptions view** (an action list, sorted by ₹ at stake). Tabs, each with a count and ₹ total:
1. Unpaid > 60 days (split 61–90 / 90+)
2. Delivered, not invoiced
3. Negative margin (Booked ones tagged "re-quote")
4. Amounts corrected, confirm
5. Invoice before booking
6. Cancelled with amounts
7. (collapsed) Possibly stale status

Each row shows job, branch, salesperson, customer, ₹, age and a suggested action. **CSV export** for each tab, ready to send to a branch.
- A **job drawer** shows raw and cleaned values side by side, with the rules that fired.
- *Decision:* exceptions ignore the **month** filter, because they're a to-do list as of today (otherwise selecting "November" would hide almost all overdue invoices). They respect every other filter, and the section is clearly labelled.

### 3.3 Data quality page (Part B)
Rendered from `issues.json` and `summary.json`, so **the report can't drift from the code**:
1. Headline: before/after table plus a **waterfall chart** (raw → −duplicates → +FX → 10× fix → −cancelled → clean).
2. Issue catalogue: count, description, handling (fixed / excluded / flagged), the reason, and 3 example rows each, with raw vs clean shown.
3. **Branch data-hygiene scorecard:** issues per branch per 100 jobs. This closes the "nobody trusts branch data" loop.
4. **"Send back to branches"** list, with a per-branch CSV download:
   - Mumbai: salesperson names → use a dropdown fed by the HR roster.
   - Pune: zone tag → derive zone from the branch; never type it.
   - All branches: date format → date pickers / ISO dates; stop round-tripping CSV through Excel.
   - Bengaluru, Chennai, Delhi, Jaipur, Guwahati: confirm the 9 corrected amounts. Add validation that forces a confirmation when GP% falls outside −30%…+50%.
   - Kolkata, Kochi, Pune, Ludhiana, Chennai: confirm the 7 invoice and booking dates.
   - 9 branches: raise the 18 missing invoices (₹41 L).
   - 10 cancelled jobs with amounts: confirm the status and zero the amounts.
   - Source system: make job_no a unique key (prevents duplicates).
   - **Not** sent back: FX conversion (central finance's job) and negative margins (a sales or commercial issue, not a data issue).

### 3.4 Enquiry tracker (Part C)
**Data model** (Postgres):
```sql
enquiries (
  id uuid pk default gen_random_uuid(),
  owner_name text not null,            -- salesperson (→ owner_id uuid once auth exists)
  branch text not null,
  customer_name text not null,
  contact_name text not null, contact_phone text, contact_email text,
  mode text not null check (mode in ('Air','Sea')),
  direction text check (direction in ('Import','Export')),
  origin text not null, destination text not null,       -- IATA (Air) / UN/LOCODE (Sea), validated
  volume_value numeric not null check (volume_value > 0),
  volume_unit text not null check (volume_unit in ('kg','cbm','teu')),  -- default kg for Air, TEU for Sea
  stage text not null default 'New' check (stage in ('New','Quoted','Won','Lost')),
  follow_up_date date not null,
  quoted_amount_inr numeric, lost_reason text, notes text,
  created_at timestamptz default now(), updated_at timestamptz default now(), closed_at timestamptz
);
enquiry_events (id, enquiry_id fk, from_stage, to_stage, note, created_at)  -- audit trail, funnel analytics later
```

**Screens:**
- **Follow-ups first:** **Overdue** (red, days overdue), **Due today** (amber), **Next 7 days**. Each row has quick actions: *Mark quoted*, *Reschedule*, *Won*, *Lost*. Won and Lost drop out of the follow-up lists.
- **Pipeline:** stage tabs with counts, plus a searchable table. A Kanban board is optional and only if time allows.
- **Add enquiry** (side sheet):
  - Validation is shared between client and server (Zod).
  - Port code combobox seeded from the 28 codes in the dataset; free text is allowed but checked against the mode format.
  - Customer combobox over the 80 known customers, with an "Existing customer · ₹X revenue in last 3 months" badge. This is a small CRM ↔ dashboard link.
- **Stage rules:**
  - New → Quoted requires the next follow-up date (forwarders chase quotes).
  - → Lost requires a reason (price / transit time / space / customer postponed / other). This is the data sales leadership will want.
  - Closed enquiries can be reopened.
- **"Today" is computed in Asia/Kolkata.** Vercel runs in UTC, so between 00:00 and 05:30 IST a naive server would think it's still yesterday.
- **Demo data:** about 10 seed enquiries with dates **relative to today**, so reviewers always see overdue and due-today items, plus a "Reset demo data" button.
- **Demo identity:** a "Viewing as: [salesperson]" picker, clearly labelled *"demo only, not access control"*, to show the per-salesperson view that the README's login design would enforce.
- **Abuse limits on a public URL:** server-side validation, field length caps, a cap on total rows, no hard deletes.

**Login approach (README section; not built):**
- **Authentication:** company SSO (Microsoft Entra ID or Google Workspace, whichever SAR uses) restricted to SAR email domains. Implemented with Supabase Auth, Auth.js or Clerk.
- **Authorisation:**
  - a `profiles` table (user_id, salesperson, branch, zone, role: `sales | branch_head | zonal_head | admin`);
  - `enquiries.owner_id` is set **server-side from the session**, never accepted from the client;
  - **Postgres Row-Level Security** enforces scope in the database itself: sales see `owner_id = auth.uid()`, branch heads their branch, zonal heads their zone, admins everything;
  - UI filters are a convenience, not the security boundary.
- **Operations:** an admin can reassign a departing salesperson's enquiries; every change goes to the audit log.
- The same roles later default the dashboard to the user's own zone or branch.

---

## 4. Technical architecture

### 4.1 Stack and why
| Layer | Choice | Why |
|---|---|---|
| App | **Next.js (App Router) + TypeScript** | One deployable for the dashboard, server actions for the CRM, and a public URL on Vercel in minutes |
| UI | Tailwind + shadcn/ui + Recharts | Accessible, professional components quickly; small charting surface |
| Data pipeline | **TypeScript, pure functions + Vitest** | One language. The same rule engine can later validate each branch's weekly upload in the browser ("another week" item). |
| Independent check | `analysis/reference_check.py` (pandas) | A second implementation must match the TS totals **to the rupee**. That's how we prove "correct". |
| Dashboard data | Clean JSON generated at build time, then client-side filtering | 1,385 rows is about 60 KB gzipped, so filters are instant and there's no DB to fail. At 100k+ rows, aggregates would move to SQL. |
| CRM store | **Managed Postgres via the Vercel Marketplace** (Neon or Supabase, confirmed with `vercel integration discover` in Phase 4), accessed only from server actions with Drizzle | No DB keys in the browser; real persistence across devices; RLS-ready for the login design. Watch-out: Supabase's free tier pauses after 7 days idle, which would break the live URL before the interview. Neon wakes on demand. Add a keep-alive schedule if we use Supabase. |
| Hosting | Vercel + GitHub integration | Auto-deploy on push, preview URLs |

### 4.2 Repo layout
```
data/raw/shipments.xlsx              original, never modified
data/reference/branches.json         branch → zone master
data/reference/salespeople.json      roster + aliases
data/reference/fx-rates.json         monthly USD/INR + source URL; AED via peg
data/clean/{jobs,issues,summary}.json   generated by `npm run clean` (prebuild)
scripts/clean.ts                     CLI entry for the pipeline
src/lib/pipeline/read.ts             xlsx reader: keeps the raw cell *type* (text vs date serial)
src/lib/pipeline/rules/*.ts          one file per rule: dedupe, dates, currency, decimal-shift, names, zone, cancelled, flags
src/lib/pipeline/index.ts            runs rules in order, records a waterfall step after each
src/lib/metrics/{definitions,aggregate,exceptions}.ts
src/lib/config.ts                    thresholds (60 days, margin bands, stale-status days) in one place
src/lib/format.ts                    ₹ Cr/L formatting (en-IN), IST date helpers
src/app/(dashboard)/page.tsx, data-quality/, enquiries/, definitions/
src/components/...
analysis/exploration/*.py            today's profiling scripts (kept as evidence)
analysis/reference_check.py          independent pandas reconciliation → reference.json
tests/                               vitest: rules, pipeline invariants, metrics, reconciliation
README.md, AI_LOG.md
```

### 4.3 Pipeline design
- Each rule is `{ id, title, severity, action: 'fixed'|'excluded'|'flagged', sendBack, apply(rows) → { rows, issues[] } }`.
- Each issue records: `rule_id, job_no, field, raw_value, clean_value, confidence, note`.
- After each rule, the pipeline records totals, which gives the waterfall for free and guarantees it reconciles.
- **Dates:**
  - Read the xlsx **cell type and raw serial**; convert Excel serial → `YYYY-MM-DD` ourselves.
  - Store dates as ISO strings everywhere. **Never** use JS `Date` in the data layer: timezone shifts produce off-by-one days, and `new Date('03/11/2026')` gets read as US format.
- **Money:** keep `revenue_orig`, `cost_orig`, `currency_orig`, `fx_rate`, and derived `revenue_inr`, `cost_inr`, `gp_inr`. Round only for display.

### 4.4 Testing and verification
1. **Rule unit tests** built from real rows: SAR27047 date swap, SAR27487 revenue 10×, SAR27266 cost 10×, `Rahul  Sharma`, the Pune/North rows, and the ambiguous-date cases.
2. **Invariants after cleaning:**
   - 1,500 unique job_no;
   - all booking dates within 1 Sep – 30 Nov;
   - every amount in INR;
   - each branch maps to one zone;
   - every salesperson is in the 24-person roster;
   - the waterfall steps sum exactly to the final total.
3. **Cross-implementation reconciliation:** TS totals = pandas totals (revenue, GP, jobs, per zone).
4. **Metric tests:**
   - GP% is weighted;
   - days-to-pay excludes unpaid invoices;
   - the sum over zones equals the total;
   - filters compose correctly.
5. **E2E smoke test** (Playwright, if time allows): pages load, a filter changes the KPIs, a created enquiry persists after reload.
6. **Manual QA on the production URL:** desktop and mobile widths, empty filter combinations, slow network.

---

## 5. Build phases and commit plan
They read the git history, so we commit small and meaningful, as we go.

| Phase | Time | Deliverable | Example commits |
|---|---|---|---|
| 0 Setup | 0.5h | git init, Next.js + Tailwind + shadcn + Vitest, push to GitHub, **deploy skeleton to Vercel on day 1** | `chore: scaffold Next.js app` |
| 1 Pipeline | 1.5h | reference data (verified FX), reader, rules, tests, pandas reconciliation | `feat(pipeline): fix Excel day/month swap`, `test: reconcile totals with pandas reference` |
| 2 Dashboard | 2.5h | metrics layer and tests, URL filters, KPI cards, takeaways, zone/branch, salespeople, exceptions + CSV + job drawer | `feat(dashboard): exceptions view with CSV export` |
| 3 DQ page | 1h | generated report, waterfall, branch scorecard, send-back CSVs | `feat(dq): data quality report from pipeline output` |
| 4 Enquiries | 1.5h | provision DB, schema/migration, server actions, UI, seeds, IST logic, tests | `feat(crm): follow-up lists (overdue / due today)` |
| 5 Docs & QA | 1h | README, AI_LOG, QA on production, rehearse a live change | `docs: README with decisions and login design` |
| **Total** | **~8h** | (brief says ~6h; Part C is the first thing to cut) | |

**Cut order if short on time:**
1. Kanban board
2. Demo identity picker
3. Customer badge
4. Job drawer
5. Stale-status list

**Stretch goals (only once A, B and C are solid; these fit an *AI* Product Engineer role):**
- **S1 AI enquiry capture:** paste an enquiry email or WhatsApp message; Claude extracts customer, mode, origin/destination, volume and contact into the form. **The salesperson confirms; nothing is saved automatically.** This solves a real daily chore.
- **S2 AI meeting brief:** an LLM phrases a summary from the *pre-computed* aggregates only, with a verifier that rejects any number not present in the input (guards against the "impressive but wrong numbers" failure the brief warns about).
- **S3 Weekly upload:** a branch uploads this week's sheet and the same rule engine returns its issue list instantly. This fixes data at source.

---

## 6. Key decisions and trade-offs (copied into the README)
1. **Booking month** drives the month filter: every job has a booking date, and 251 have no invoice. Finance might prefer invoice month; that would be a one-line change in `config.ts`.
2. **Revenue = all non-cancelled jobs**, including ones not yet invoiced (shown as a note line). Cancelled jobs are excluded and reported as a rate.
3. **10× errors are corrected, not excluded**: the job happened, and the other side of the row plus the margin distribution give strong evidence for the fix. Every correction is flagged for branch confirmation and visible in the app.
4. **FX at the monthly average reference rate** for the booking month; the impact of the choice of rate is quantified (±₹3.5 L per ₹1).
5. **As-of = latest date in the data (15 Dec 2026)**, not today, so ageing isn't inflated by payments missing from the extract.
6. **Days-to-pay uses paid invoices only**, always shown next to the open-invoice aging, because on its own it flatters collections.
7. **Static JSON + client-side filtering** for the dashboard (simple, fast, fine at this scale); Postgres only where writes are needed.
8. **Deterministic takeaways rather than LLM text** on the dashboard: correctness comes before flair.

## 7. AI usage plan (for AI_LOG.md)
- We keep `AI_LOG.md` **while building**: key prompts, what the model produced, what we checked, and what was wrong. We record **only real failures we actually catch**, never invented ones.
- Known traps we'll test for specifically (these make good log entries *if they happen*):
  - naive date parsing (`new Date('03/11/2026')` read as US format; timezone off-by-one from Excel serials);
  - averaging per-job GP% instead of weighting;
  - including unpaid invoices in days-to-pay;
  - summing mixed currencies;
  - "today" computed in UTC rather than IST;
  - double counting duplicates.
- The pandas reference check exists partly to *catch* AI-written TS logic that is wrong.

## 8. Risks and mitigations
| Risk | Mitigation |
|---|---|
| FX values are provisional | Verify against FBIL in Phase 1; one JSON file; impact quantified |
| Ambiguous dates misassigned | Explicit rule; 147 rows tagged low-confidence; impact on month totals reported |
| DB down or paused when reviewers open the link | Neon (wakes on demand) or a keep-alive schedule; tracker shows a friendly error instead of crashing |
| Public URL spam on the CRM | Server validation, length and row caps, reset button |
| Timezone bugs | ISO date strings in the data layer; IST helper for "today"; tests around midnight IST |
| Running over time | Deploy on day 1; Part C cut order defined; stretch goals only after the core is done |

## 9. Preparing for the 45-minute live-change call
Likely asks, and where each would live:
| Ask | Location | Effort |
|---|---|---|
| Change the overdue threshold (60 → 45 days) | `lib/config.ts` | 1 line |
| Add a customer filter | `lib/metrics/definitions.ts` + filter bar component | about 10 lines |
| Add a KPI (e.g. cancellation rate) | `definitions.ts` + KPI grid | about 15 lines |
| Switch the month basis to invoice month | `config.ts` | 1 line |
| Add a new exception type | one rule in `lib/metrics/exceptions.ts` | about 15 lines |
| Add a field to enquiries | migration + Zod schema + form | about 20 lines |

The code must stay small, typed and obvious; that's the reason for one language and config-driven rules.

## 10. Open questions
**For you:**
1. Are you comfortable with React/Next.js and TypeScript for the live-change call? If you know Python or another stack much better, we should consider it, because you'll be editing this code live in front of them.
2. Do you have GitHub and Vercel accounts ready? (The Vercel CLI isn't installed yet: `npm i -g vercel`.)
3. When exactly did the email arrive? The 72-hour deadline runs from then.
4. Should we attempt stretch goal S1 (AI enquiry capture) if time allows?

**Optional email to SAR (nishant.sharma@sartransport.com), early, stating assumptions** ("I'm proceeding with X unless you'd prefer otherwise"):
- FX convention (invoice-date rate vs monthly average)
- month basis (booking vs invoice)
- treatment of revenue on uninvoiced jobs

They reply within a working day, so we don't wait; we build on the documented assumptions.
