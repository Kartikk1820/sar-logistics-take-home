import sys, pandas as pd, numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_columns',30); pd.set_option('display.max_rows',300)
df = pd.read_pickle(sys.argv[1])
print(pd.crosstab([df['mode'], df.direction], [df.origin.str.len(), df.destination.str.len()]))
print("\norigins:", df.groupby('mode').origin.unique().to_dict())
print("dests:", df.groupby('mode').destination.unique().to_dict())
INDIA_AIR={'BOM','DEL','MAA','BLR','AMD','CCU','HYD','COK'}
isin = lambda c: c.startswith('IN') if len(c)==5 else c in INDIA_AIR
df['o_in']=df.origin.map(isin); df['d_in']=df.destination.map(isin)
print("\n", pd.crosstab(df.direction,[df.o_in, df.d_in]))
bad = df[((df.direction=='Export')&~df.o_in)|((df.direction=='Import')&~df.d_in)|(df.origin==df.destination)]
print("direction/route mismatches:", len(bad)); print(bad[['job_no','mode','direction','origin','destination']].head(10))
# mode vs code length
mm = df[((df['mode']=='Air')&((df.origin.str.len()!=3)|(df.destination.str.len()!=3)))|((df['mode']=='Sea')&((df.origin.str.len()!=5)|(df.destination.str.len()!=5)))]
print("mode/code mismatches:", len(mm)); print(mm[['job_no','mode','origin','destination','revenue','currency']].head(10))
# outliers: GP% outside band, per currency-normalised
x = df[(df.revenue>0)].copy(); x['gpp']=(x.revenue-x.cost)/x.revenue
print("\nGP% band check: <-0.3 or >0.35"); print(x[(x.gpp<-0.3)|(x.gpp>0.35)][['job_no','branch','mode','revenue','cost','currency','status','gpp']])
print("\nmild negative (-0.3..0):"); print(x[(x.gpp<0)&(x.gpp>=-0.3)][['job_no','branch','salesperson','mode','revenue','cost','currency','status','gpp']])
# INR small values
print("\nINR revenue < 15000 (excluding 0):"); print(df[(df.currency=='INR')&(df.revenue>0)&(df.revenue<15000)][['job_no','mode','revenue','cost','currency']])
# revenue by mode INR
print(df[(df.currency=='INR')&(df.revenue>0)].groupby('mode').revenue.describe())
# round numbers
print("\nround cost (multiple of 100000):"); print(df[(df.cost>0)&(df.cost%100000==0)][['job_no','revenue','cost']])
print("\nrevenue==cost:", ((df.revenue==df.cost)&(df.revenue>0)).sum())
