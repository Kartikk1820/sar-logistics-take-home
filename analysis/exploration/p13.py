import sys, pandas as pd, numpy as np
sys.path.insert(0, sys.argv[2]); from clean_dates import *
raw = pd.read_excel(sys.argv[1], dtype=object); raw['revenue']=raw.revenue.astype(float); raw['cost']=raw.cost.astype(float)
u = raw.drop_duplicates().copy()
print("unique-row currency counts:", u.currency.value_counts().to_dict())
# naive read: what a normal tool does (Excel dates as-is, strings dd/mm)
def naive(v):
    if v is None or (isinstance(v,float) and pd.isna(v)): return pd.NaT
    if isinstance(v,str): return pd.to_datetime(v, dayfirst=True)
    return pd.Timestamp(v)
nb = u.booking_date.map(naive)
print("naive booking months:", nb.dt.to_period('M').value_counts().sort_index().to_dict())
ni, npay = u.invoice_date.map(naive), u.payment_date.map(naive)
d = (npay-ni).dt.days; print("naive days-to-pay: mean %.1f, negatives %d, min %d" % (d.mean(), (d<0).sum(), d.min()))
u['inv']=pd.to_datetime(u.invoice_date.map(fix_simple)); u['bk']=pd.to_datetime([fix_booking(b,i.date() if pd.notna(i) else None) for b,i in zip(u.booking_date,u.inv)])
g=(u.revenue-u.cost)/u.revenue.replace(0,np.nan)
print("10x rows by branch:", u[(g>0.6)|(g<-3)].branch.value_counts().to_dict())
print("inv<bk by branch:", u[u.inv<u.bk].branch.value_counts().to_dict())
dn = u[(u.status=='Delivered')&u.inv.isna()]; print("delivered-no-invoice:", len(dn), "rev ₹%.1f L" % (dn.revenue.sum()/1e5), dn.branch.value_counts().to_dict(), "currencies", dn.currency.value_counts().to_dict())
cr = u[(u.status=='Cancelled')&(u.revenue>0)]; print("cancelled-with-rev by branch:", cr.branch.value_counts().to_dict())
print("cancel rate by branch %:", (u.groupby('branch').status.apply(lambda s:(s=='Cancelled').mean()*100)).round(1).to_dict())
sp = u.salesperson; print("name variants rows:", sp.isin(['priya nair','Priya N','rahul sharma','Rahul  Sharma','RAHUL SHARMA','Rahul S']).sum())
