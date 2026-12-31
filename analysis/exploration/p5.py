import sys, openpyxl, collections, datetime as dt
wb = openpyxl.load_workbook(sys.argv[1]); ws = wb.worksheets[0]
cells = list(ws.iter_rows(min_row=2))
hdr = [c.value for c in next(ws.iter_rows(min_row=1,max_row=1))]
H = {h:i for i,h in enumerate(hdr)}
for col in ['booking_date','invoice_date','payment_date']:
    i=H[col]; ct=collections.Counter()
    for row in cells:
        c=row[i]
        if isinstance(c.value,dt.datetime):
            ct[(c.number_format, 'swap-fit' if c.value.day in (9,10,11,12) else 'NOFIT')]+=1
    print(col, ct)
print("\nbooking_date NOFIT examples:")
i=H['booking_date']; n=0
for row in cells:
    c=row[i]
    if isinstance(c.value,dt.datetime) and c.value.day not in (9,10,11,12):
        n+=1
        if n<=25: print("  ", c.number_format, c.value.date(), "| inv:", row[H['invoice_date']].value, "| pay:", row[H['payment_date']].value, "|", row[H['status']].value, row[0].value)
print("total NOFIT", n)
