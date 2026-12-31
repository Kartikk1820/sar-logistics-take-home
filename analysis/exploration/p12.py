import sys, pandas as pd, numpy as np
sys.path.insert(0, sys.argv[2]); from clean_dates import *
pd.set_option('display.width',250); pd.set_option('display.max_columns',30); pd.set_option('display.max_rows',300)
raw = pd.read_excel(sys.argv[1], dtype=object); raw['revenue']=raw.revenue.astype(float); raw['cost']=raw.cost.astype(float)
cr = lambda v: f"₹{v/1e7:,.2f} Cr"
def line(t, d): print(f"{t:58s} rev {cr(d.revenue.sum()):>12s}  GP {cr((d.revenue-d.cost).sum()):>11s}  GP% {100*(d.revenue-d.cost).sum()/d.revenue.sum():5.2f}%  jobs {len(d)}")
line("0. Raw sheet, summed naively", raw)
s1 = raw.drop_duplicates().copy(); line("1. - remove 30 exact duplicates", s1)
s1['inv']=pd.to_datetime(s1.invoice_date.map(fix_simple)); s1['bk']=pd.to_datetime([fix_booking(b,i.date() if pd.notna(i) else None) for b,i in zip(s1.booking_date,s1.inv)])
USD = {9:95.8, 10:95.2, 11:93.5}  # provisional monthly avg, verify vs FBIL
s1['fx']=np.where(s1.currency=='USD', s1.bk.dt.month.map(USD), np.where(s1.currency=='AED', s1.bk.dt.month.map(USD)/3.6725, 1.0))
s2=s1.copy(); s2['revenue']*=s2.fx; s2['cost']*=s2.fx; line("2. + convert USD/AED to INR (monthly rate)", s2)
s3=s2.copy(); s3['gpp']=(s3.revenue-s3.cost)/s3.revenue.replace(0,np.nan)
r10 = s3.gpp>0.6; c10 = s3.gpp<-3
s3.loc[r10,'revenue']/=10; s3.loc[c10,'cost']/=10; line(f"3. + correct 10x entries ({r10.sum()} rev, {c10.sum()} cost)", s3)
s4=s3[s3.status!='Cancelled']; line("4. - exclude cancelled jobs (10 carried revenue)", s4)
print("\nPune zone fix and name merge change no totals, only the splits.\n")
d=s4.copy(); d['gp']=d.revenue-d.cost
d.loc[d.branch=='Pune','zone']='West'
canon = lambda s: {'priya nair':'Priya Nair','priya n':'Priya Nair','rahul sharma':'Rahul Sharma','rahul s':'Rahul Sharma'}.get(' '.join(s.lower().split()), s)
d['sp']=d.salesperson.map(canon)
z=d.groupby('zone').agg(rev=('revenue','sum'),gp=('gp','sum'),jobs=('job_no','count')); z['gpp']=z.gp/z.rev*100; print(z.sort_values('rev',ascending=False).round(0))
b=d.groupby(['zone','branch']).agg(rev=('revenue','sum'),gp=('gp','sum'),jobs=('job_no','count')); b['gpp']=b.gp/b.rev*100; print(b.sort_values('gpp').round(1))
sp=d.groupby(['sp','branch']).agg(rev=('revenue','sum'),gp=('gp','sum'),jobs=('job_no','count')); sp['gpp']=sp.gp/sp.rev*100
print("\nTop/bottom salespeople by GP:"); print(sp.sort_values('gp',ascending=False).round(1).iloc[[0,1,2,3,-4,-3,-2,-1]])
# Rahul Sharma before/after merge
print("\nRahul Sharma raw-name rows vs merged:", (d.salesperson=='Rahul Sharma').sum(), "->", (d.sp=='Rahul Sharma').sum(), "| Priya:", (d.salesperson=='Priya Nair').sum(), "->", (d.sp=='Priya Nair').sum())
rk = sp.reset_index().sort_values('rev',ascending=False).reset_index(drop=True)
rk_raw = d.groupby('salesperson').revenue.sum().sort_values(ascending=False).reset_index()
print(" Rahul rank by revenue: raw(best variant) #", rk_raw.index[rk_raw.salesperson=='Rahul Sharma'][0]+1, " merged #", rk.index[rk.sp=='Rahul Sharma'][0]+1)
print(" Priya rank by revenue: raw #", rk_raw.index[rk_raw.salesperson=='Priya Nair'][0]+1, " merged #", rk.index[rk.sp=='Priya Nair'][0]+1)
# mode/direction
m=d.groupby(['mode','direction']).agg(rev=('revenue','sum'),gp=('gp','sum'),jobs=('job_no','count')); m['gpp']=m.gp/m.rev*100; print(m.round(1))
# receivables
asof=pd.Timestamp('2026-12-15'); d['pay']=pd.to_datetime(d.payment_date.map(fix_simple))
inv=d[d.inv.notna()]; paid=inv[inv.pay.notna()]; unpaid=inv[inv.pay.isna()].copy(); unpaid['age']=(asof-unpaid.inv).dt.days
print(f"\ninvoiced {len(inv)}, paid {len(paid)}, avg days to pay {(paid.pay-paid.inv).dt.days.mean():.1f}, median {(paid.pay-paid.inv).dt.days.median()}")
print(f"unpaid {len(unpaid)} = {cr(unpaid.revenue.sum())}; aging buckets:"); print(pd.cut(unpaid.age,[-1,30,60,90,999],labels=['0-30','31-60','61-90','90+']).value_counts().sort_index().to_dict())
print(" >60d value:", cr(unpaid[unpaid.age>60].revenue.sum()))
print("\nExceptions: neg margin", (d.gp<0).sum(), "| unpaid>60d", (unpaid.age>60).sum(), "| delivered no inv", ((d.status=='Delivered')&d.inv.isna()).sum(), "| inv<bk", (d.inv<d.bk).sum())
print("negative-margin GP total:", cr(d[d.gp<0].gp.sum()))
print("non-INR share of revenue:", f"{100*d[d.currency!='INR'].revenue.sum()/d.revenue.sum():.1f}%")
print("revenue by status:", (d.groupby('status').revenue.sum()/1e7).round(2).to_dict())
print("revenue invoiced vs not:", cr(d[d.inv.notna()].revenue.sum()), cr(d[d.inv.isna()].revenue.sum()))
