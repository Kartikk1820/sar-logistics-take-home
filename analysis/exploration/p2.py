import sys, openpyxl, collections, datetime as dt
wb = openpyxl.load_workbook(sys.argv[1])
ws = wb.worksheets[0]
rows = list(ws.iter_rows(values_only=True))
hdr, data = rows[0], rows[1:]
print("rows:", len(data))
# type distribution per column
for i,h in enumerate(hdr):
    types = collections.Counter(type(r[i]).__name__ for r in data)
    print(f"{h:14s}", dict(types))
# number formats of date cells
fmts = collections.Counter()
for row in ws.iter_rows(min_row=2):
    for c in row:
        if isinstance(c.value, dt.datetime): fmts[(c.column_letter, c.number_format)] += 1
print(fmts)
# categorical value counts
for h in ['branch','zone','salesperson','mode','direction','currency','status']:
    i = hdr.index(h)
    print("\n==", h); 
    for k,v in collections.Counter(repr(r[i]) for r in data).most_common(): print("  ",k,v)
