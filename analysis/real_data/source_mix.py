"""Which sources each round uses, how hard they are, and the question-level design effect."""
import sys, pandas as pd, numpy as np
pd.set_option('display.width',220)
a=pd.read_parquet(sys.argv[1],columns=['item','round','source','id','h','bot','model','loss','fc','resolved_to','market_value_on_due_date','imputed']).astype({'item':str,'round':str,'source':str,'fc':str,'model':str,'id':str})
i=a.drop_duplicates('item'); print(i.pivot_table(index='round',columns='source',values='item',aggfunc='size').fillna(0).astype(int).tail(16).to_string())
h=a[a.model=='Always 0.5']; print(i.groupby('source').resolved_to.mean())
b=a[~a.bot]; L=b.groupby(['round','source']).loss.median().unstack(); L=b.groupby(['round','source','fc']).loss.mean().groupby(['round','source']).median().unstack(); print(L.round(2).tail(16).to_string())
# difficulty change: within-source vs mix. ref models present both sides
# cross-round design effect: pair loss gaps clustered
g=b[~b.imputed]; out=[]
for t,x in g.groupby('round'):
    if x.fc.nunique()<10: continue
    p=x.pivot_table(index=['source','id','item'],columns='fc',values='loss').dropna(axis=1); 
    if p.shape[1]<4: continue
    rng=np.random.default_rng(0); 
    for _ in range(60):
        u,v=rng.choice(p.shape[1],2,replace=False); d=p.iloc[:,u]-p.iloc[:,v]; e=d-d.mean(); n=len(d)
        iid=(e**2).sum()/n**2; cl=(e.groupby(level=['source','id']).sum()**2).sum()/n**2
        out.append((t,cl/iid if iid>0 else np.nan,n,e.groupby(level=['source','id']).ngroups))
o=pd.DataFrame(out,columns=['t','deff','n','nq']); print('deff cluster by question',o.deff.describe(), (o.n/o.deff).median(), o.n.median(), o.nq.median())
