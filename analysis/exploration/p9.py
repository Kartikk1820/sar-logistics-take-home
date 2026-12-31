import sys, collections, re, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',30); pd.set_option('display.max_rows',300)
df = pd.read_pickle(sys.argv[1])
# whitespace / case anomalies in every string column
for c in ['branch','zone','salesperson','customer','mode','direction','origin','destination','currency','status']:
    s=df[c].astype(str); bad = (s!=s.str.strip()) | s.str.contains('  ')
    if bad.any(): print("whitespace in", c, bad.sum(), s[bad].unique()[:5])
# customers
cust = df.customer.value_counts(); print("\nunique customers:", len(cust))
norm = lambda x: re.sub(r'[^a-z]','', x.lower().replace('private','pvt').replace('limited','ltd'))
g = collections.defaultdict(list)
for k,v in cust.items(): g[norm(k)].append((k,v))
print("customer groups w/ variants:")
for k,vs in g.items():
    if len(vs)>1: print("  ", vs)
print("\nall customers:"); print(cust.to_string())
