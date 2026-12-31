import sys, openpyxl, collections, datetime as dt, pandas as pd
sys.path.insert(0, sys.argv[2])
from clean_dates import *
pd.set_option('display.width',250); pd.set_option('display.max_columns',30); pd.set_option('display.max_rows',200)
wb = openpyxl.load_workbook(sys.argv[1]); ws = wb.worksheets[0]
rows = list(ws.iter_rows(values_only=True)); hdr, data = rows[0], rows[1:]
seen=set(); recs=[]
for r in data:
    if r in seen: continue
    seen.add(r); recs.append(dict(zip(hdr,r)))
df = pd.DataFrame(recs)
df['inv']=df.invoice_date.map(fix_simple); df['pay']=df.payment_date.map(fix_simple)
df['bk']=[fix_booking(b,i) for b,i in zip(df.booking_date, df.inv)]
for c in ['bk','inv','pay']: df[c]=pd.to_datetime(df[c])
print("ranges:"); print(df[['bk','inv','pay']].agg(['min','max']))
print("booking by month:", df.bk.dt.to_period('M').value_counts().sort_index().to_dict())
cols=['job_no','branch','status','bk','inv','pay','revenue','currency']
q = lambda m,t: (print(f"\n## {t}: {m.sum()}"), print(df[m][cols].head(8)))
q(df.inv < df.bk, "invoice before booking")
q(df.pay < df.inv, "payment before invoice")
q(df.pay.notna() & df.inv.isna(), "payment without invoice")
q((df.inv-df.bk).dt.days>60, "invoice >60d after booking")
print("\nstatus x has_invoice x has_payment"); print(pd.crosstab(df.status,[df.inv.notna(), df.pay.notna()]))
q((df.status=='Cancelled') & (df.revenue>0), "cancelled with revenue")
q((df.status=='Cancelled') & df.inv.notna(), "cancelled with invoice")
q((df.status=='Delivered') & df.inv.isna(), "delivered no invoice")
q((df.status=='Booked') & df.inv.notna(), "booked with invoice")
print("\ninv->pay days:"); print(((df.pay-df.inv).dt.days).describe())
asof = max(df.bk.max(), df.inv.max(), df.pay.max()); print("max date in data:", asof)
unpaid = df.inv.notna() & df.pay.isna() & (df.status!='Cancelled')
for ref in [asof, pd.Timestamp('2026-11-30'), pd.Timestamp('2026-12-31')]:
    print(" unpaid >60d as of", ref.date(), ((ref-df.inv).dt.days>60)[unpaid].sum())
df.to_pickle(sys.argv[3])
