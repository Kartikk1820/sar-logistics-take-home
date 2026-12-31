"""Date handling for the Excel day/month swap.

The source was a dd/mm/yyyy CSV opened in a US-locale Excel. Excel turned any
date whose day was <= 12 into a real date with day and month swapped, and left
dates with day >= 13 as text. So every cell has two candidate readings:

  text '15/11/2026'           -> 15 Nov 2026 (unambiguous)
  date cell 2026-03-11        -> as-is 11 Mar 2026, swapped 3 Nov 2026

We work with datetime.date only (no timezones), so there is no off-by-one risk.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

_DMY = re.compile(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})$")
_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


@dataclass(frozen=True)
class DateCandidates:
    kind: str            # 'blank' | 'text' | 'excel_date'
    as_is: date | None   # the value exactly as stored
    swapped: date | None # day and month exchanged (same as as_is when not swappable)

    @property
    def swappable(self) -> bool:
        return self.kind == "excel_date" and self.as_is != self.swapped


def candidates(value) -> DateCandidates:
    if value is None or (isinstance(value, str) and not value.strip()):
        return DateCandidates("blank", None, None)
    if isinstance(value, str):
        s = value.strip()
        m = _DMY.match(s)
        if m:
            d = date(int(m[3]), int(m[2]), int(m[1]))
            return DateCandidates("text", d, d)
        m = _ISO.match(s)
        if m:
            d = date(int(m[1]), int(m[2]), int(m[3]))
            return DateCandidates("text", d, d)
        raise ValueError(f"Unrecognised date text: {value!r}")
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        if value.day <= 12:
            return DateCandidates("excel_date", value, date(value.year, value.day, value.month))
        return DateCandidates("excel_date", value, value)
    raise ValueError(f"Unrecognised date value: {value!r}")


def in_range(d: date | None, lo: date, hi: date) -> bool:
    return d is not None and lo <= d <= hi


def describe_raw(value) -> str:
    """Human-readable description of a raw cell, for the issue log and job drawer."""
    if value is None:
        return "(blank)"
    if isinstance(value, datetime):
        return f"date cell {value:%d-%b-%Y}"
    if isinstance(value, date):
        return f"date cell {value:%d-%b-%Y}"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return repr(value) if isinstance(value, str) else str(value)
