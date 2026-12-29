"""How far and how alike forecasters miss: distance from the market or crowd, correlation by kinship, skill across sources."""
import sys, pandas as pd, numpy as np, re, json
from scipy import stats
a=pd.read_parquet(sys.argv[1])
for c in ('fc','round','source','item','org','model_org','model'): a[c]=a[c].astype(str)
a=a[~a.bot]; a=a[a.groupby(['fc','round']).imputed.transform('mean')<=.05]
def base(m):
    m=re.sub(r'[^a-z0-9.]+','-',m.lower()); m=re.split(r'-(zero-shot|scratchpad|superforecaster|run-variant)',m)[0]
    return re.sub(r'-(adaptive|high|medium|low|max|standard|pro-max|web|128k|1024|\d{4,5}|thinking.*).*$','',m)
rows=[];Dv=[];sc=[]
for t,x in a.groupby('round'):
    if t<'2025-10': continue
    for mk,y in x.groupby('market'):
        Q=y.pivot(index='fc',columns='item',values='forecast'); inf=y.drop_duplicates('item').set_index('item').loc[Q.columns]
        q=Q.values.astype(float); n,J=q.shape
        if n<15 or J<40: continue
        md=y.drop_duplicates('fc').set_index('fc').loc[Q.index]; bs=md.model.map(base).values; og=md.model_org.values; org=md.org.values
        ref=inf.market_value_on_due_date.values.astype(float) if mk else np.median(q,0); ok=np.isfinite(ref); E=q[:,ok]-ref[ok]
        if ok.sum()<40: continue
        C=np.corrcoef(E+1e-9*np.random.default_rng(0).normal(size=E.shape)); iu=np.triu_indices(n,1)
        lab=(org=='ForecastBench')
        kind=np.where(bs[iu[0]]==bs[iu[1]],'same base model',np.where((og[iu[0]]==og[iu[1]]),'same lab','different lab'))
        both=lab[iu[0]]&lab[iu[1]]
        rows.append(pd.DataFrame(dict(t=t,mk=mk,kind=np.where(both,kind,'involves outside team'),c=C[iu])))
        # scale: log|dev| anova
        A=np.abs(E)+.005; l=np.log(A); r=l-l.mean(); sc.append(dict(t=t,mk=mk,q_share=l.mean(0).var()/l.var(),m_share=l.mean(1).var()/l.var(),zero=(np.abs(E)<.01).mean(),p50=np.median(np.abs(E)),p90=np.quantile(np.abs(E),.9),p99=np.quantile(np.abs(E),.99),rms=np.sqrt((E**2).mean()),kurt=stats.kurtosis(E.ravel())))
        # share of squared deviation from top 10% questions
        s2=(E**2).mean(0); s2=np.sort(s2)[::-1]; sc[-1]['top10q']=s2[:max(1,len(s2)//10)].sum()/s2.sum()
R=pd.concat(rows); print(R.groupby(['mk','kind']).c.agg(['median','mean','size']).round(3)); S=pd.DataFrame(sc); print(S.groupby('mk').median(numeric_only=True).round(3).T)
# cross-domain skill: per round model means per source, noise corrected correlation
def crossdom(x):
    x=x.assign(r=x.loss-x.groupby('item').loss.transform('mean')); x['h']=x.item.map({i:k%2 for k,i in enumerate(np.random.default_rng(1).permutation(x.item.unique()))}); return x
xx=[]
for t,x in a.groupby('round'):
    if x.fc.nunique()<15: continue
    x=crossdom(x); p=x.groupby(['fc','source','h']).r.mean().unstack(['source','h']); 
    for s1 in p.columns.levels[0]:
        for s2 in p.columns.levels[0]:
            if s1>s2 or s1 not in p or s2 not in p: continue
            A=p[s1];B=p[s2]
            if A.shape[1]<2 or B.shape[1]<2: continue
            cv=lambda u,v: np.cov(u,v)[0,1]
            c12=np.mean([cv(A[i],B[j]) for i in (0,1) for j in (0,1)]) if s1!=s2 else cv(A[0],A[1])
            xx.append((t,s1,s2,c12,cv(A[0],A[1]),cv(B[0],B[1])))
X=pd.DataFrame(xx,columns=['t','s1','s2','c12','v1','v2']); G=X.groupby(['s1','s2'])[['c12','v1','v2']].mean(); G['rho']=G.c12/np.sqrt(G.v1.clip(lower=1e-7)*G.v2.clip(lower=1e-7)); print(G.rho.unstack().round(2)); print('sd skill by source',np.sqrt(G.xs(0,level=0) if 0 else G[G.index.get_level_values(0)==G.index.get_level_values(1)].v1).round(4))
