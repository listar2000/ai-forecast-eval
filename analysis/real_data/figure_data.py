"""Every series drawn on the slides that is not already in the other JSON outputs.
usage: figure_data.py <derived dir>  ->  <derived dir>/figures.json, matrix.npz"""
import sys, json, re, numpy as np, pandas as pd
from scipy import stats
D = sys.argv[1]; F = {}
a = pd.read_parquet(D + '/panel.parquet')
for c in ('id', 'source', 'round', 'org', 'model', 'model_org', 'item', 'fc'): a[c] = a[c].astype(str)
a = a[~a.bot]; F['forecasts'] = len(a); F['items'] = int(a.item.nunique()); F['forecasters'] = int(a.fc.nunique())
F['questions'] = int((a.source + a.id).nunique())
# 1. who answers what: forecaster x round, share of the round's rows actually answered
a['ans'] = ~a.imputed
ni = a.groupby('round').item.nunique(); T = list(ni.index)
c = a.groupby(['fc', 'round']).ans.sum().unstack().reindex(columns=T); C = (c / ni).fillna(0)
P = c.notna(); first = P.values.argmax(1); last = len(T) - 1 - P.values[:, ::-1].argmax(1)
o = np.lexsort((P.sum(1).values, last, first)); np.savez(D + '/matrix.npz', C=C.values[o], P=P.values[o], first=first[o], last=last[o])
S = P.values.astype(int) @ P.values.T.astype(int); iu = np.triu_indices(len(S), 1)
F['matrix'] = dict(n=len(P), rounds=T, cells=int(P.values.sum()), density_rows=float((~a.imputed).sum() / (len(P) * ni.sum())),
    never_meet=float((S[iu] == 0).mean()), one_round=float((P.sum(1) == 1).mean()), full=float((C.values[P.values] >= .95).mean()), per_round=P.sum().tolist(), items=ni.tolist(),
    top_life=int(P.sum(1).max()))
# 2. humans: answers per person and per question
h = pd.read_parquet(D + '/humans.parquet'); h['q'] = h.source.astype(str) + '|' + h.id.astype(str)
for g, x in h.groupby('grp'):
    n = x.groupby('user_id').q.nunique(); k = x.groupby('q').user_id.nunique()
    F['human_' + str(g)] = dict(people=len(n), per_person=sorted(map(int, n)), per_question=sorted(map(int, k)), overdisp=float(k.var() / (k.mean() * (1 - k.mean() / len(n)))),
                                median=float(n.median()), questions=int(len(k)))
bad = (h.forecast < 0) | (h.forecast > 1); F['human_bad'] = [int(bad[h.grp == 'public'].sum()), int((h.grp == 'public').sum())]
pub = h[(h.grp == 'public') & ~bad].groupby('q').forecast.median(); k = h[h.grp == 'super'].groupby('q').user_id.nunique().reindex(pub.index).fillna(0)
unc = np.minimum(pub, 1 - pub); mk = pd.Series(pub.index.str.split('|').str[0].isin(['manifold', 'metaculus', 'polymarket', 'infer']), pub.index)
F['super_choice'] = {('market' if m else 'dataset'): [float(v) for v in stats.spearmanr(k[mk == m], unc[mk == m])] + [int((mk == m).sum())] for m in (True, False)}
F['super_scatter'] = [[round(float(unc[q]), 3), int(k[q]), bool(mk[q])] for q in pub.index]
# 3. clean blocks for error analysis
b = a[a.groupby(['fc', 'round']).imputed.transform('mean') <= .05]
b = b.assign(peer=b.loss - b.groupby('item').loss.transform('mean'))
sk = pd.read_csv(D + '/skill_models.csv'); sk['peer'] = sk.fc.map(b.groupby('fc').peer.mean())
r = sk['first'].rank(method='dense'); F['n_ranked'] = len(sk)
F['entry'] = {m: float(stats.spearmanr(r, sk[m])[0]) for m in ('raw', 'peer', 'fe')}
bins = [0, 1, 15, 30, 38, 43]; g = sk.groupby(pd.cut(r, bins))
F['cohort'] = dict(first=[T[i] for i in bins[:-1]], n=g.size().tolist(), **{m: [[float(v) for v in x] for x in g[m].quantile([.25, .5, .75]).unstack().values] for m in ('raw', 'peer', 'fe')})
x = sk[sk['first'] < '2026-10-01']; F['entry_before_oct'] = [float(stats.spearmanr(x['first'].rank(), x[m])[0]) for m in ('raw', 'fe')]
# 4. source mix and difficulty (median forecaster's Brier by source)
it = b.drop_duplicates('item'); F['mix'] = it.pivot_table(index='round', columns='source', values='item', aggfunc='size').fillna(0).astype(int).to_dict('list')
L = b.groupby(['round', 'source', 'fc']).loss.mean().groupby(['round', 'source']).median().unstack(); F['src_brier'] = {s: [None if np.isnan(v) else round(float(v), 4) for v in L[s]] for s in L}
# 5. distance from the crowd: tail of |q - market price| vs a textbook simulation
m = b[b.market & (b['round'] >= '2025-10') & b.market_value_on_due_date.notna()]; d = (m.forecast - m.market_value_on_due_date).abs().values
xs = [0, .005, .01, .02, .03, .05, .075, .1, .125, .15, .2, .25, .3, .4, .5, .6, .7, .8]
F['dev'] = dict(n=len(d), x=xs, real=[float((d > v).mean()) for v in xs], q={str(q): float(np.quantile(d, q)) for q in (.5, .9, .99)}, within1=float((d <= .01).mean()), max_textbook=.145)
s2 = m.assign(s=(m.forecast - m.market_value_on_due_date) ** 2).groupby(['round', 'item']).s.mean().reset_index()
sh = [np.sort(v.s.values)[::-1] for _, v in s2.groupby('round') if len(v) >= 40]; grid = np.linspace(0, 1, 21)
F['conc'] = dict(x=grid.tolist(), y=np.median([np.interp(grid, np.linspace(0, 1, len(v) + 1), np.r_[0, np.cumsum(v) / v.sum()]) for v in sh], 0).tolist(), rounds=len(sh))
# 6. one long-lived pair, round by round (errors clustered by question)
b['q'] = b.source + '|' + b.id; cnt = b.groupby('fc')['round'].nunique().sort_values(ascending=False)
cand = list(cnt.index[:14]); pairs = {}
w = {t: x[x.fc.isin(cand)].pivot_table(index=['q', 'item'], columns='fc', values='loss') for t, x in b.groupby('round')}
for i in range(len(cand)):
    for j in range(i):
        out = []
        for t, p in w.items():
            if cand[i] in p and cand[j] in p:
                e = (p[cand[i]] - p[cand[j]]).dropna()
                if len(e) < 100: continue
                g0 = e.mean(); r0 = e - g0; out.append((t, float(g0), float(np.sqrt((r0.groupby(level='q').sum() ** 2).sum()) / len(e)), float(np.sqrt((r0 ** 2).sum()) / len(e)), len(e)))
        if len(out) >= 14: pairs[cand[j] + ' vs ' + cand[i]] = out
F['pairs'] = pairs; F['long_lived'] = cnt.head(14).to_dict()
json.dump(F, open(D + '/figures.json', 'w'))
