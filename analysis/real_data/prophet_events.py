"""Event-side facts from Prophet Arena: price shape, dependence inside events, families, calibration, timing, leakage audit."""
import sys, json, re, numpy as np, pandas as pd
D, OUT = sys.argv[1], sys.argv[2]; o = {}
e = pd.read_parquet(D + '/pa3000_events.parquet'); c = pd.read_parquet(D + '/pa3000_contracts.parquet')
o['events'], o['contracts'] = len(e), len(c)
e = e.merge(c.groupby('submission_id').agg(sm=('mid', 'sum')), left_on='submission_id', right_index=True)
lad = c.groupby('submission_id').name.agg(lambda s: np.mean([bool(re.search(r'(above|below|at least|over |under |or more|or higher|or lower|\+|before|by )', str(v).lower())) for v in s]))
e['lad'] = e.submission_id.map(lad)
def kind(r):   # uses titles and prices only, never outcomes
    if r.n == 1: return 'single yes/no'
    if r.category == 'Mentions' or 'MENTION' in r.series or 'SAY' in r.series: return 'mentions'
    if .8 <= r.sm <= 1.35: return 'one winner'
    return 'ladder' if r.lad >= .5 else 'other multi'
e['kind'] = e.apply(kind, axis=1); o['kinds'] = e.kind.value_counts().to_dict()
o['one_winner_check'] = float((e[e.kind == 'one winner'].n_yes == 1).mean())
m = c.merge(e[['submission_id', 'category', 'series', 'kind', 'n', 'horizon_d']], on='submission_id')
q = m[(m.spread <= .1) & (m.yes_ask > 0) & (m.yes_bid > 0) & (m.yes_ask < 100)].copy()
o['tight'], o['tight_events'] = len(q), int(q.submission_id.nunique()); q['r'] = q.y - q.mid; q['loss'] = q.r ** 2
q['w'] = 1 / q.groupby('submission_id').k.transform('size'); inn = (q.mid > .2) & (q.mid < .8)
o['in_20_80'] = float(inn.mean()); o['in_20_80_event_weighted'] = float((q.w * inn).sum() / q.w.sum()); o['mean_v'] = float((q.mid * (1 - q.mid)).mean())
o['hist'] = (np.histogram(q.mid, np.linspace(0, 1, 21))[0] / len(q)).round(4).tolist()
def deff(x):
    z = x.loss - x.loss.mean(); s = z.groupby(x.submission_id).sum(); return float((s ** 2).sum() / (z ** 2).sum())
o['deff'] = {'all': [len(q), int(q.submission_id.nunique()), deff(q)], **{k: [len(x), int(x.submission_id.nunique()), deff(x)] for k, x in q.groupby('kind')}}
def cal(x):
    s = x.r.groupby(x.submission_id).sum(); return dict(n=len(x), ev=int(x.submission_id.nunique()), price=float(x.mid.mean()), yes=float(x.y.mean()), gap=float(x.r.mean()), se=float(np.sqrt((s ** 2).sum()) / len(x)))
bins = [0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1]
multi = q[q.kind != 'one winner']
o['cal_one'] = [cal(x) for _, x in q[q.kind == 'one winner'].groupby(pd.cut(q[q.kind == 'one winner'].mid, bins), observed=True)]
o['cal_multi'] = [cal(x) for _, x in multi.groupby(pd.cut(multi.mid, bins), observed=True)]
mid = q[(q.mid > .1) & (q.mid < .9)]
o['cal_kind'] = {k: cal(x) for k, x in mid.groupby('kind')}; o['cal_kind_tight2'] = {k: cal(x) for k, x in mid[mid.spread <= .021].groupby('kind')}
o['cal_multi_all'] = cal(mid[mid.kind != 'one winner']); o['cal_multi_tight2'] = cal(mid[(mid.kind != 'one winner') & (mid.spread <= .021)]); o['cal_multi_long'] = cal(mid[(mid.kind != 'one winner') & (mid.horizon_d > 28)]); o['cal_multi_short'] = cal(mid[(mid.kind != 'one winner') & (mid.horizon_d <= 28)])
E = q.assign(v=q.mid * (1 - q.mid)).groupby('submission_id').agg(v=('v', 'mean'), loss=('loss', 'mean'), bias=('r', 'mean'), s=('series', 'first'), cat=('category', 'first'))
def icc(d, g):
    k = d.groupby(g).transform('size'); d, g = d[k > 1], g[k > 1]; n = d.groupby(g).size(); N, G = n.sum(), len(n); mu = d.groupby(g).mean()
    b = (n * (mu - d.mean()) ** 2).sum() / (G - 1); w = ((d - g.map(mu)) ** 2).sum() / (N - G); n0 = (N - (n ** 2).sum() / N) / (G - 1); return float((b - w) / (b + (n0 - 1) * w))
rng = np.random.default_rng(0)
o['icc'] = {k: [icc(E[k], E.s), float(np.quantile([icc(pd.Series(rng.permutation(E[k].values), E.index), E.s) for _ in range(300)], .95)), icc(E[k], E['cat'])] for k in ('v', 'loss', 'bias')}
s = e.series.value_counts(); o['families'] = dict(n=len(s), singletons=int((s == 1).sum()), top10=float(s.head(10).sum() / len(e)), effective=float(1 / ((s / len(e)) ** 2).sum()), top=s.head(12).to_dict())
o['horizon'] = e.horizon_d.quantile([.05, .25, .5, .75, .95]).to_dict(); o['dup_titles'] = int(e.duplicated('title').sum())
def td(t):
    M = re.search(r'-(\d\d)(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d\d)', t); return pd.Timestamp(f'20{M[1]}-{M[2].title()}-{M[3]}') if M and 1 <= int(M[3]) <= 31 else pd.NaT
late = e.event_ticker.map(td).pipe(lambda x: x.notna() & (e.snapshot.dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize() > x))
o['late_events'] = int(late.sum()); L = q[q.submission_id.isin(e.submission_id[late])]; o['late_by_cat'] = L.groupby('category').agg(ev=('submission_id', 'nunique'), loss=('loss', 'mean'), expect=('mid', lambda s: (s * (1 - s)).mean())).T.to_dict()
json.dump(o, open(OUT, 'w'), default=float, indent=1); print(json.dumps({k: v for k, v in o.items() if k not in ('cal_one', 'cal_multi')}, default=float, indent=0))
