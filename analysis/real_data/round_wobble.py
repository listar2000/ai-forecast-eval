"""How much a pair of forecasters' gap moves between rounds, against what independent questions would give."""
# how much does a model's edge move from round to round, beyond question sampling (clustered by question)?
import sys, pandas as pd, numpy as np
a=pd.read_parquet(sys.argv[1],columns=['item','round','source','id','bot','loss','fc','imputed','market']).astype({'item':str,'round':str,'source':str,'fc':str,'id':str})
a=a[~a.bot]; a=a[a.groupby(['fc','round']).imputed.transform('mean')<=.05]
a['q']=a.source+a.id; cnt=a.groupby('fc')['round'].nunique(); keep=cnt[cnt>=8].index; a=a[a.fc.isin(keep)]
P={}
for t,x in a.groupby('round'):
    p=x.pivot_table(index=['q','item'],columns='fc',values='loss',aggfunc='first').dropna(axis=1)
    c=p.columns
    for i in range(len(c)):
        for k in range(i):
            d=p[c[i]]-p[c[k]]; e=d-d.mean(); n=len(d); P.setdefault((c[i],c[k]),[]).append((t,d.mean(),(e**2).sum()/n**2,(e.groupby(level='q').sum()**2).sum()/n**2,n))
R=[]
for k,v in P.items():
    if len(v)<6: continue
    v=pd.DataFrame(v); R.append((len(v),v[1].var(ddof=1),v[2].mean(),v[3].mean(),abs(v[1].mean())))
R=pd.DataFrame(R,columns=['nr','obs','iid','cl','gap']); m=R.mean(); print(len(R),m, 'obs/iid',m.obs/m.iid,'cl/iid',m.cl/m.iid,'extra sd',np.sqrt(max(m.obs-m.cl,0)),'sd obs',np.sqrt(m.obs), 'per-round sampling sd',np.sqrt(m.cl))
