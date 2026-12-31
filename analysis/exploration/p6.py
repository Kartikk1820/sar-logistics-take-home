import sys, openpyxl, collections, datetime as dt
wb = openpyxl.load_workbook(sys.argv[1]); ws = wb.worksheets[0]
rows = list(ws.iter_rows(values_only=True)); hdr, data = rows[0], rows[1:]
H = {h:i for i,h in enumerate(hdr)}
WIN0, WIN1 = dt.date(2026,9,1), dt.date(2026,11,30)
def strp(s): d,m,y = map(int, s.split('/')); return dt.date(y,m,d)
amb=[]; 
for r in data:
    v=r[H['booking_date']]
    if isinstance(v,dt.datetime) and v.day in (9,10,11,12):
        asis = v.date(); swapped = dt.date(v.year, v.day, v.month)
        a_in = WIN0<=asis<=WIN1; s_in = WIN0<=swapped<=WIN1
        if a_in and s_in: amb.append((r[0], asis, swapped, r[H['invoice_date']]))
print("ambiguous booking dates (both readings inside Sep-Nov):", len(amb))
# can invoice date resolve?
res=collections.Counter()
for job, a, s, inv in amb:
    if inv is None: res['no invoice']+=1; continue
    invd = strp(inv) if isinstance(inv,str) else dt.date(inv.year, inv.day, inv.month)
    ok_a = a<=invd; ok_s = s<=invd
    res[(ok_a, ok_s)]+=1
print("  resolve via booking<=invoice (asis_ok, swapped_ok):", res)
for x in amb[:8]: print("  ", x)
# swap-fit booking where swapped reading falls in Dec (outside window)?
out=collections.Counter()
for r in data:
    v=r[H['booking_date']]
    if isinstance(v,dt.datetime) and v.day in (9,10,11,12):
        s=dt.date(v.year,v.day,v.month); out[s.month]+=1
print("swapped booking months:", out)
