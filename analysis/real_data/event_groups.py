"""Do events in one topic and round move together? Variance of a forecaster pair's mean loss gap in a (round, topic) cell,
around that pair's own topic average, against what independent events would give. Usage: python -I event_groups.py D/panel.parquet out.json"""
import sys, json, itertools
import numpy as np, pandas as pd
a = pd.read_parquet(sys.argv[1], columns=['item', 'round', 'source', 'id', 'bot', 'loss', 'fc', 'imputed']).astype({'item': str, 'round': str, 'source': str, 'fc': str, 'id': str})
a = a[~a.bot & ~a.imputed]; cnt = a.groupby('fc')['round'].nunique(); keep = cnt[cnt >= 8].index; a = a[a.fc.isin(keep)]
a['topic'] = a.source.replace({s: 'news questions' for s in ('infer', 'manifold', 'metaculus', 'polymarket', 'kalshi')})
rec = []
for (t, s), x in a.groupby(['round', 'topic']):
    p = x.pivot_table(index=['id', 'item'], columns='fc', values='loss'); p = p.loc[:, p.notna().mean() > .95].dropna()
    if len(p) < 20: continue
    V = p.to_numpy(); c = list(p.columns); g = p.index.get_level_values('id')
    G = pd.get_dummies(g).to_numpy(float)
    for i, k in itertools.combinations(range(len(c)), 2):
        d = V[:, i] - V[:, k]; e = d - d.mean(); n = len(d)
        rec.append((s, c[i], c[k], t, d.mean(), (e ** 2).sum() / n / (n - 1), ((G.T @ e) ** 2).sum() / n ** 2, n))
r = pd.DataFrame(rec, columns='topic a b t gap iid cl n'.split()); o = {}
for s, x in r.groupby('topic'):
    q = x.groupby(['a', 'b']).agg(nr=('gap', 'size'), obs=('gap', 'var'), iid=('iid', 'mean'), cl=('cl', 'mean'), n=('n', 'mean')); q = q[q.nr >= 6]; m = q.mean()
    o[s] = dict(pairs=len(q), deff=m.obs / m.iid, by_question=m.cl / m.iid, n=m.n, n_eff=m.n * m.iid / m.obs); print(s, {k: round(float(v), 2) for k, v in o[s].items()})
json.dump(o, open(sys.argv[2], 'w'), default=float)
