# AI log

I built this with **Claude Code** (Claude Opus 5.5) writing most of the code. My job was to direct it, check the numbers, and decide. Everything below happened during this build; nothing is invented. The key protection was making the AI's work *checkable*:
- a second, independent implementation of the cleaning rules in pandas, which must agree with the app to the rupee;
- 31 automated tests;
- looking at every screen in a real browser.

## Most important prompts

1. **Analysis before any code.**
   > "First analyze all the things, then make a plan for how we are going to build this. While analysing this data think like a data analyst, and while thinking about the solution and building, think like a professional software developer. Make a very detailed plan first. Also read about the company and their work, so we understand their needs and build something that solves their problem, not just a project."

   This produced the column-by-column profiling (`analysis/exploration/`) that found all ten issues before a line of app code existed, plus `PLAN.md`.

2. **Stack and scope.**
   > "If they didn't specify any tech stack then use Angular and Django … first we have to finish what is needed and what is asked by them [before the extra AI feature]."

   This kept the build on Parts A, B and C, in that order, and pushed the AI enquiry-capture idea to "another week".

3. **Cross-checking a second AI.**
   > "This analysis is returned by ChatGPT. Is there any part helpful for us?"

   Comparing two AIs' readings of the same file surfaced a real error (mistake 1 below).

4. **Making the numbers verifiable.** The instruction behind `analysis/reference_check.py`: re-implement the cleaning rules separately in pandas, with no shared code, and make the Django tests fail if the app's revenue, GP, jobs per month, revenue per zone, overdue count or days-to-pay ever disagree with it.

## Where the AI got it wrong, and how it was caught

### 1. ChatGPT would have kept ₹1.06 Cr of cost that never happened
- **What it said:** keep all "20 negative-margin rows" in the totals as genuine losses.
- **What was wrong:** 5 of those 20 are cost entries with an extra zero. SAR27266, for example, shows cost ₹14,00,000 against revenue ₹1,64,470, a −751% margin. It also missed 4 revenue entries inflated 10×, because those show +91% margins rather than negative ones.
- **How it was caught:** the margin distribution. Normal jobs sit between 6% and 25%. Those nine rows sit at +91% or −750%, and dividing the suspect field by 10 puts every one of them back at 6–24%.
- **Impact if followed:** GP understated by ₹26 L, and Bengaluru, Chennai, Delhi, Jaipur and Guwahati shown with fake losses. (ChatGPT also counted 121 foreign-currency jobs; one of them is a duplicate row, so the true count is 120.)

### 2. Claude's built-in knowledge of the exchange rate was out of date
- **What happened:** while planning, Claude's default assumption for USD/INR was about ₹85–88 (from its training data).
- **How it was caught:** I insisted on real rates for Sep–Nov 2026. Market data showed about **₹93–96**: the rupee was near 97 in early October.
- **Impact:** using the stale rate would have understated foreign-currency revenue by roughly ₹30 L. The rates used are documented with their source in `backend/data/reference/fx_rates.json`.

### 3. The plan overcounted "ambiguous" dates: 147 vs 93
- **What happened:** the first profiling said 147 booking dates could be read either way.
- **How it was caught:** when the real pipeline was written, it logged only 93. Rather than accept either number, I checked the difference. The extra 54 are dates like 10/10 or 11/11, which read the same either way and so aren't ambiguous at all.
- **Lesson:** the first analysis is a hypothesis; the reconciled pipeline is the answer.

### 4. A "before cleaning" statistic was computed *after* cleaning
- **What happened:** to show why the date fix matters, Claude added a "naive read" calculation (trusting Excel's date cells). It ran after the pipeline had already overwritten those cells, so it reported **0 months** and **0 rows outside the window**.
- **How it was caught:** zero months is impossible for 1,500 jobs; a sanity read of the summary.
- **The fix:** compute it right after removing duplicates, before any cell is touched. The correct result (12 months instead of 3; average days-to-pay 14.3 instead of 42.7) is now shown on the Data Quality page.

### 5. Stage changes returned stale history
- **What happened:** the enquiry "transition" API returned the enquiry with its *old* event list. Django had cached the events (`prefetch_related`) before the new event was written.
- **How it was caught:** a unit test expected 3 events after New → Quoted → Lost and got 2.
- **The fix:** re-read the enquiry after saving.

### 6. Smaller things found by looking at the screen
- Revenue bars were drawn on top of the numbers.
- Angular stripped the space between a branch name and its zone ("AhmedabadWest").
- The first "overdue" talking point said "the top 3 customers hold 12%". That's true but useless. It now says the ₹4.74 Cr is spread across 73 customers, so it's a collections-process problem, not one bad account.

## Where AI helped most
- **Profiling speed:** every column was checked for type mixing, duplicates, mappings, ranges and logic within minutes, including working out the Excel day/month-swap mechanism from cell types and number formats.
- **Boilerplate:** Django models, serializers and tests; Angular components, forms and charts.
- **Second opinions:** comparing ChatGPT's reading with Claude's showed where each was weak.

## What I'd still verify by hand before trusting it in production
- The FX convention, with SAR finance (monthly average vs the rate on each invoice).
- The 9 corrected amounts, with the branches (the send-back CSV lists them).
- The thresholds for "stale status", with ops.
