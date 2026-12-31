import sys, openpyxl, collections, datetime as dt
wb = openpyxl.load_workbook(sys.argv[1]); ws = wb.worksheets[0]
rows = list(ws.iter_rows(values_only=True)); hdr, data = rows[0], rows[1:]
H = {h:i for i,h in enumerate(hdr)}
# duplicates
c = collections.Counter(r[0] for r in data)
d = {k:v for k,v in c.items() if v>1}
print("dup job_nos:", len(d), "extra rows:", sum(v-1 for v in d.values()))
exact = collections.Counter(tuple(r) for r in data)
print("exact dup rows (extra):", sum(v-1 for v in exact.values() if v>1))
n=0
for k in list(d)[:6]:
    for r in data:
        if r[0]==k: print("  ", r)
    print()
# near-dups: same job_no but differing fields
diffcols = collections.Counter()
for k in d:
    rs = [r for r in data if r[0]==k]
    for i,h in enumerate(hdr):
        if len(set(repr(r[i]) for r in rs))>1: diffcols[h]+=1
print("fields that differ within dup groups:", diffcols)
# job_no format
fmt = collections.Counter(('SAR' if r[0].startswith('SAR') else 'other', len(r[0])) for r in data)
print("job_no formats:", fmt)
nums = sorted(int(r[0][3:]) for r in data if r[0][3:].isdigit()); print("job range", nums[0], nums[-1], "unique", len(set(nums)))
# branch->zone
bz = collections.defaultdict(collections.Counter)
for r in data: bz[r[H['branch']]][r[H['zone']]]+=1
for b,z in sorted(bz.items()): print(f"  {b:12s}", dict(z))
# salesperson->branch
sb = collections.defaultdict(collections.Counter)
for r in data: sb[r[H['salesperson']]][r[H['branch']]]+=1
for s,b in sorted(sb.items()): print(f"  {s:18s}", dict(b))
