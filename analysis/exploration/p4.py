import sys, openpyxl, collections, datetime as dt, re
wb = openpyxl.load_workbook(sys.argv[1]); ws = wb.worksheets[0]
rows = list(ws.iter_rows(values_only=True)); hdr, data = rows[0], rows[1:]
H = {h:i for i,h in enumerate(hdr)}
for col in ['booking_date','invoice_date','payment_date']:
    i=H[col]
    print("\n=====", col)
    pat = collections.Counter()
    strday = collections.Counter(); strmon = collections.Counter()
    dtday = collections.Counter(); dtmon = collections.Counter()
    for r in data:
        v=r[i]
        if isinstance(v,str):
            p = re.sub(r'\d','9',v); pat[p]+=1
            m = re.match(r'(\d{2})/(\d{2})/(\d{4})$', v)
            if m: strday[int(m[1])]+=1; strmon[(int(m[2]),m[3])]+=1
            else: print("  odd str:", repr(v))
        elif isinstance(v,dt.datetime):
            pat['DATETIME']+=1; dtday[v.day]+=1; dtmon[(v.month,v.year)]+=1
    print(" patterns", pat)
    print(" str  dd range", min(strday) if strday else None, max(strday) if strday else None, " str months", sorted(strmon.items()))
    print(" dt   day dist", sorted(dtday.items()))
    print(" dt   month dist", sorted(dtmon.items()))
