"""Catalogue of every data-quality rule the pipeline can raise.

The Data Quality page is rendered from this catalogue plus the issues the
pipeline actually logged, so the written report cannot drift from the code.

action:
  fixed    - value corrected, corrected value used in all numbers
  excluded - row left out of financial KPIs
  flagged  - kept as-is, surfaced for someone to check

tier (see TIERS below): who can resolve it - fixed (we can), ask (someone in the
organisation must confirm the real value), not_ours (we have no authority).
"""

# The four questions asked of every row. A job takes the HARDEST tier of any
# issue on it (clean < fixed < ask < not_ours), so a row marked "fixed" has
# nothing on it that needs a person.
TIER_ORDER = ["clean", "fixed", "ask", "not_ours"]
TIERS = {
    "clean": {
        "label": "Correct",
        "question": "1. Is the data correct?",
        "answer": "Yes. Every check passed and nothing was changed.",
        "owner": "Nobody: use as is.",
    },
    "fixed": {
        "label": "Fixed by us",
        "question": "2. Not correct: can we correct it directly?",
        "answer": "Yes. A rule we can prove from the sheet itself or from a master list (branch to zone, roster, "
                  "exchange rate) gives one right answer, so we corrected it and say so.",
        "owner": "Data team (us). Branches are told so the habit changes.",
    },
    "ask": {
        "label": "Needs your input",
        "question": "3. Not correct: can it be corrected with input from the organisation?",
        "answer": "Yes, but only after someone who knows the real value confirms it. Until then the figure we used "
                  "is provisional and is labelled that way.",
        "owner": "Branch head, or the zonal head for a branch that doesn't answer.",
    },
    "not_ours": {
        "label": "Not ours to change",
        "question": "4. No authority to correct it",
        "answer": "We do not alter these. We validate, keep or exclude them from the KPIs, and report them to the "
                  "team that owns the record.",
        "owner": "Accounts / Finance (invoices, payments, cancellations) or the pricing owner.",
    },
}

RULES = {
    "DUPLICATE_ROW": {
        "title": "Exact duplicate rows",
        "action": "excluded",
        "tier": "fixed",
        "description": "The same job appears twice with all 16 fields identical.",
        "why": "Identical in every field, so keeping both would double-count revenue, cost and jobs. The first occurrence is kept.",
        "send_back": True,
        "fix_at_source": "Make job_no a unique key in the branch sheet / booking system so a job cannot be entered twice.",
    },
    "JOB_NO_CONFLICT": {
        "title": "Same job number, different details",
        "action": "excluded",
        "tier": "ask",
        "description": "A job number repeats but the rows disagree on at least one field.",
        "why": "We cannot tell which version is right, so the first row is kept and the others are listed for the branch.",
        "send_back": True,
        "fix_at_source": "Make job_no a unique key; corrections should edit the job, not add a row.",
    },
    "DATE_DAY_MONTH_SWAPPED": {
        "title": "Dates with day and month swapped by Excel",
        "action": "fixed",
        "tier": "fixed",
        "description": (
            "The date columns mix two kinds of cell. Dates whose day is 13 or more are text such as '15/11/2026'. "
            "Dates whose day is 12 or less were turned by a US-locale Excel into real dates with day and month swapped, "
            "so 3 Nov 2026 ('03/11/2026') became 11 March 2026."
        ),
        "why": (
            "Every text date has a day of 13-31, and every Excel date cell in invoice/payment has a 'day' of 9-12, "
            "which are the true months Sep-Dec. Reading those cells day-first puts every booking inside Sep-Nov 2026."
        ),
        "send_back": True,
        "fix_at_source": "Enter dates with a date picker or as YYYY-MM-DD, and do not open the CSV export in Excel before sending it.",
    },
    "DATE_AMBIGUOUS": {
        "title": "Booking dates that read validly both ways",
        "action": "flagged",
        "tier": "ask",
        "description": (
            "A few booking dates were entered correctly in the first place, so a date cell showing e.g. 11 Oct could be "
            "11 Oct (correct) or 10 Nov (swapped). Both readings fall inside the booking window."
        ),
        "why": (
            "Swapped is by far the dominant pattern, so these are read as swapped, unless the swapped date would come "
            "after the job's invoice date while the other reading would not. Tagged low-confidence; month totals can "
            "shift by at most these rows."
        ),
        "send_back": False,
        "fix_at_source": "Covered by the date-entry fix above.",
    },
    "DATE_OUT_OF_RANGE": {
        "title": "Date outside the plausible range",
        "action": "flagged",
        "tier": "ask",
        "description": "Neither reading of the date falls in the expected period.",
        "why": "Kept as read, flagged for the branch to confirm.",
        "send_back": True,
        "fix_at_source": "Validate dates against the job's booking period at entry.",
    },
    "FOREIGN_CURRENCY": {
        "title": "Amounts in USD and AED",
        "action": "fixed",
        "tier": "fixed",
        "description": "Some jobs are billed in USD or AED. Summing them as if they were rupees understates revenue.",
        "why": (
            "Converted to INR at the monthly average USD/INR rate for the booking month; AED is derived from USD "
            "through the fixed 3.6725 peg. Both revenue and cost use the same rate, so the job's GP% is unchanged."
        ),
        "send_back": False,
        "fix_at_source": "Keep the billing currency, but also record the exchange rate actually used on the invoice.",
    },
    "AMOUNT_10X": {
        "title": "Revenue or cost entered 10x too large",
        "action": "fixed",
        "tier": "ask",
        "description": (
            "A handful of jobs have an extra zero in revenue or in cost, giving margins of +90% or -750% "
            "when typical jobs run at 6%-25%."
        ),
        "why": (
            "Only corrected when the margin is implausible and dividing the suspect field by 10 lands the job back "
            "inside the normal band. The job clearly happened, so excluding it would also be wrong. Every correction "
            "is flagged for the branch to confirm."
        ),
        "send_back": True,
        "fix_at_source": "Ask the branch to confirm the true amount. Add an entry check that asks for confirmation when GP% is outside -30%...+50%.",
    },
    "IMPLAUSIBLE_MARGIN": {
        "title": "Implausible margin, no safe correction",
        "action": "flagged",
        "tier": "not_ours",
        "description": "Margin is far outside the normal band but a 10x correction does not explain it.",
        "why": "Kept as entered and flagged; guessing would be worse than asking.",
        "send_back": True,
        "fix_at_source": "Branch to confirm revenue and cost.",
    },
    "CANCELLED_WITH_AMOUNT": {
        "title": "Cancelled jobs that still carry revenue and cost",
        "action": "excluded",
        "tier": "not_ours",
        "description": "Most cancelled jobs have zero revenue and cost, but some still show amounts (none were invoiced).",
        "why": "A cancelled job is not revenue. All cancelled jobs are left out of financial KPIs and reported as a cancellation count instead.",
        "send_back": True,
        "fix_at_source": "Confirm the job really was cancelled, then zero its amounts (or reopen it if it was not).",
    },
    "SALESPERSON_ALIAS": {
        "title": "Salesperson name spelled several ways",
        "action": "fixed",
        "tier": "fixed",
        "description": "The same person appears under different spellings, e.g. 'RAHUL SHARMA', 'Rahul  Sharma' (two spaces), 'Rahul S'.",
        "why": (
            "Matched to the sales roster ignoring case and spacing, plus a short list of known abbreviations. "
            "All variants sit in Mumbai, which has exactly these two salespeople, confirming the match. "
            "Without this, the ranking splits one person into several and under-ranks them."
        ),
        "send_back": True,
        "fix_at_source": "Choose the salesperson from a dropdown fed by the HR roster instead of typing the name.",
    },
    "UNKNOWN_SALESPERSON": {
        "title": "Salesperson not on the roster",
        "action": "flagged",
        "tier": "ask",
        "description": "A name that matches nobody on the sales roster.",
        "why": "Kept as entered and flagged; it may be a new joiner or a typo.",
        "send_back": True,
        "fix_at_source": "Add the person to the roster or correct the name.",
    },
    "ZONE_MISMATCH": {
        "title": "Branch tagged with the wrong zone",
        "action": "fixed",
        "tier": "fixed",
        "description": "Pune is in the West zone everywhere except a few jobs tagged North.",
        "why": "Zone is a property of the branch, so it is taken from the branch master rather than from the row.",
        "send_back": True,
        "fix_at_source": "Derive zone automatically from the branch; do not type it.",
    },
    "UNKNOWN_BRANCH": {
        "title": "Branch not in the branch master",
        "action": "flagged",
        "tier": "ask",
        "description": "A branch name that is not one of the 12 known branches.",
        "why": "Kept as entered and flagged.",
        "send_back": True,
        "fix_at_source": "Pick the branch from a fixed list.",
    },
    "INVOICE_BEFORE_BOOKING": {
        "title": "Invoice dated before the job was booked",
        "action": "flagged",
        "tier": "ask",
        "description": "The invoice date is earlier than the booking date (both dates are unambiguous).",
        "why": "We cannot tell which of the two dates is wrong. Amounts are unaffected, so the job stays in the totals.",
        "send_back": True,
        "fix_at_source": "Branch to confirm the booking and invoice dates.",
    },
    "PAYMENT_BEFORE_INVOICE": {
        "title": "Payment dated before the invoice",
        "action": "flagged",
        "tier": "not_ours",
        "description": "Payment date is earlier than the invoice date.",
        "why": "Excluded from days-to-pay so it cannot pull the average down; flagged for the branch.",
        "send_back": True,
        "fix_at_source": "Branch to confirm the dates.",
    },
    "PAYMENT_WITHOUT_INVOICE": {
        "title": "Payment recorded with no invoice",
        "action": "flagged",
        "tier": "ask",
        "description": "The job has a payment date but no invoice date.",
        "why": "Money was received, so an invoice almost certainly exists and was not recorded. The job stays in revenue but is left out of days-to-pay and ageing, which both need an invoice date.",
        "send_back": True,
        "fix_at_source": "Record the invoice date for this payment.",
    },
    "DELIVERED_NOT_INVOICED": {
        "title": "Delivered but never invoiced",
        "action": "flagged",
        "tier": "not_ours",
        "description": "The job is marked Delivered but has no invoice date.",
        "why": "Either the service was performed and never billed (lost revenue), or the invoice was never recorded. Both need action.",
        "send_back": True,
        "fix_at_source": "Raise the invoice, or record the existing invoice date.",
    },
    "INVALID_VALUE": {
        "title": "Value outside the allowed list",
        "action": "flagged",
        "tier": "ask",
        "description": "Mode, direction, status or currency is not one of the expected values.",
        "why": "Kept as entered and flagged.",
        "send_back": True,
        "fix_at_source": "Pick these fields from fixed lists.",
    },
}
