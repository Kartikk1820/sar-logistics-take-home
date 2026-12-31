"""Indian number formatting (lakh/crore digit grouping)."""
from decimal import Decimal


def group_indian(n: int) -> str:
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if n < 0 else "") + s


def inr(amount, decimals: int = 2) -> str:
    """inr(458272.32) -> '₹4,58,272.32'"""
    d = Decimal(str(amount)).quantize(Decimal(1).scaleb(-decimals))
    sign = "-" if d < 0 else ""
    whole, _, frac = f"{abs(d):.{decimals}f}".partition(".")
    return f"{sign}₹{group_indian(int(whole))}" + (f".{frac}" if decimals else "")
