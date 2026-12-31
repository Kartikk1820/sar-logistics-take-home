import datetime as dt, pandas as pd
WIN0, WIN1 = dt.date(2026,9,1), dt.date(2026,11,30)
def raw_parse(v):
    """returns (asis, swapped) candidates"""
    if v is None or (isinstance(v,float) and pd.isna(v)): return None, None
    if isinstance(v,str):
        d,m,y = map(int, v.strip().split('/')); x = dt.date(y,m,d); return x, x
    if isinstance(v,(dt.datetime, pd.Timestamp)):
        a = dt.date(v.year,v.month,v.day)
        s = dt.date(v.year,v.day,v.month) if v.day<=12 else a
        return a, s
    raise ValueError(repr(v))
def fix_simple(v):
    a,s = raw_parse(v); return s
def fix_booking(v, inv):
    a,s = raw_parse(v)
    if a is None: return None
    if a==s: return a
    a_in, s_in = WIN0<=a<=WIN1, WIN0<=s<=WIN1
    if s_in and not a_in: return s
    if a_in and not s_in: return a
    if inv is not None and s>inv and a<=inv: return a
    return s
