"""Is a skipped forecast related to the topic or to how uncertain the event is? AI entries and the July 2024 human survey.
Usage: python -I who_skips.py D/panel.parquet D/humans.parquet out.json"""
import sys, json
import numpy as np, pandas as pd
from scipy import stats
d = pd.read_parquet(sys.argv[1], columns=['fc', 'item', 'round', 'source', 'bot', 'imputed', 'forecast'])
d = d[~d.bot]; d['fc'] = d.fc.astype(str); d['round'] = d['round'].astype(str)
o = {}
r = d[~d.imputed]; med = r.groupby('item', observed=True).forecast.median(); conf = (med - .5).abs() * 2
nq = d.groupby('round')['item'].nunique(); ent = r.groupby(['fc', 'round']).size(); cov = ent / ent.index.get_level_values(1).map(nq)
part = cov[(cov < .95)]; its = d.drop_duplicates('item')[['item', 'round']].assign(conf=lambda x: x.item.map(conf).astype(float))
bins = np.linspace(0, 1, 6); num = np.zeros(5); den = np.zeros(5); rho = []
for (f, t) in part.index:
    x = its[its['round'] == t]; a = x.item.isin(r[(r.fc == f) & (r['round'] == t)].item) if False else None
allr = r[['fc', 'round', 'item']]
full = its.merge(part.rename('c').reset_index()[['fc', 'round']], on='round').merge(allr.assign(a=1), on=['fc', 'round', 'item'], how='left'); full['a'] = full.a.fillna(0)
full['b'] = np.clip((full.conf * 5).astype(int), 0, 4); print('AI partial entries', len(part), full.groupby('b').a.agg(['mean', 'size']))
w = full.groupby(['fc', 'round']).apply(lambda x: stats.spearmanr(x.a, x.conf)[0] if x.a.nunique() > 1 else np.nan, include_groups=False); print('AI rho mean', w.mean(), 'se', w.std() / np.sqrt(w.notna().sum()))
al = its.merge(ent.rename('c').reset_index()[['fc', 'round']], on='round').merge(allr.assign(a=1), on=['fc', 'round', 'item'], how='left'); al['a'] = al.a.fillna(0); al['b'] = np.clip((al.conf * 5).astype(int), 0, 4)
o['ai_answer_by_conf'] = al.groupby('b').a.mean().tolist(); print('all entries', o['ai_answer_by_conf'])
h = pd.read_parquet(sys.argv[2]); h = h.groupby(['grp', 'user_id', 'source', 'id']).forecast.mean().reset_index()
pub = h[h.grp == 'public']; m = pub.groupby('id').forecast.agg(['median', 'std', 'size']); m['conf'] = (m['median'] - .5).abs() * 2; m['source'] = pub.groupby('id').source.first(); m['market'] = m.source.isin(['infer', 'manifold', 'metaculus', 'polymarket'])
for grp in ('public', 'super'):
    x = h[h.grp == grp]; U = x.user_id.nunique(); A = x.assign(a=1).pivot_table(index='user_id', columns='id', values='a', fill_value=0).reindex(columns=m.index, fill_value=0).to_numpy()
    k = A.sum(1); print(grp, A.shape, 'density', A.mean(), 'per person', np.percentile(k, [0, 25, 50, 75, 100]))
    rate = A.mean(0); m[grp] = rate
    # expected under 'picks at random, keeps own volume'
    rng = np.random.default_rng(1); S = pd.get_dummies(m.source).to_numpy(float); srcp = S.mean(0)
    def stat(A): # topic clustering: chi2 of each person's topic mix, against the group's own mix
        T = A @ S; g = T.sum(0) / T.sum(); e = A.sum(1)[:, None] * g; return ((T - e) ** 2 / e).sum()
    # null keeps person volume and question popularity
    def null():
        o_ = np.zeros_like(A); lw = np.log(np.maximum(rate, 1e-9))
        for i, n in enumerate(k.astype(int)): o_[i, np.argsort(-(lw + rng.gumbel(size=len(lw))))[:n]] = 1
        return o_
    s0 = stat(A); sn = [stat(null()) for _ in range(200)]; print(' topic clustering stat', s0, 'null', np.mean(sn), np.percentile(sn, 97.5))
    full_t = A @ S / S.sum(0); part_ = [(v > 0) & (v < 1) for v in full_t]
    o[grp] = dict(density=A.mean(), n=len(A), q=A.shape[1], per=k.tolist(), topic_stat=s0, topic_null=np.mean(sn), topic_null_hi=np.percentile(sn, 97.5), topic_rate=(A @ S / S.sum(0)).tolist(), topics=list(pd.get_dummies(m.source).columns))
    for mk in (True, False):
        y = m[m.market == mk]; print(' market' if mk else ' data', 'rho rate~conf', stats.spearmanr(y[grp], y.conf), y.groupby(pd.qcut(y.conf, 4, duplicates='drop'))[grp].agg(['mean', 'size']).round(3).to_string())
    m['cb'] = pd.cut(m.conf, [-.01, .2, .4, .6, 1.01]); z = m.groupby('cb', observed=True)[grp].agg(['mean', 'size']); print(z); o[grp]['by_conf'] = z['mean'].tolist(); o[grp]['by_conf_n'] = z['size'].tolist()
    # within person: own-confidence is only seen when answered; compare the share of answered forecasts in 35-65%
    o[grp]['mid_share'] = float(((x.forecast > .35) & (x.forecast < .65)).mean()); print(' share of answers strictly inside 35-65%', o[grp]['mid_share'])
print('AI answers inside 35-65%', ((r.forecast > .35) & (r.forecast < .65)).mean())
json.dump(o, open(sys.argv[3], 'w'), default=float)
