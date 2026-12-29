"""Two-way fixed effects over all rounds: model skill by entry date, round difficulty, overlap-graph fragility."""
import sys, json, numpy as np, pandas as pd
from scipy import stats
PANEL, OUT = sys.argv[1], sys.argv[2]
a = pd.read_parquet(PANEL)
for c in ('fc', 'round', 'item'): a[c] = a[c].astype(str)
a = a[~a.bot]; a = a[a.groupby(['fc', 'round']).imputed.transform('mean') <= .05]
g = a.groupby(['fc', 'round']).loss.agg(['mean', 'size', 'var']).reset_index()
F = sorted(g.fc.unique()); T = sorted(g['round'].unique()); fi = {f: i for i, f in enumerate(F)}; ti = {t: i for i, t in enumerate(T)}
W = np.zeros((len(F), len(T))); L = np.zeros_like(W); W[g.fc.map(fi), g['round'].map(ti)] = g['size']; L[g.fc.map(fi), g['round'].map(ti)] = g['mean']
P = W > 0; J = W.max(0); out = {}
def fe(W, L):
    ct = W.sum(0); N = np.diag(W.sum(1)) - (W / ct) @ W.T; rhs = (W * L).sum(1) - W @ ((W * L).sum(0) / ct)
    Ni = np.linalg.pinv(N); s = Ni @ rhs; return s, (W * (L - s[:, None])).sum(0) / ct, Ni
s, d, Ni = fe(W, L)
first = P.argmax(1); last = len(T) - 1 - P[:, ::-1].argmax(1)
raw = (W * L).sum(1) / W.sum(1)
out['spearman_entry_skill'] = stats.spearmanr(first, s); out['spearman_entry_raw'] = stats.spearmanr(first, raw)
out['spearman_raw_fe'] = stats.spearmanr(raw, s)[0]; out['raw_vs_fe_pair_disagree'] = float(np.mean([(raw[i] - raw[k]) * (s[i] - s[k]) < 0 for i in range(len(F)) for k in range(i)]))
co = pd.DataFrame(dict(first=first, s=s, raw=raw, d=0.)).groupby('first').agg(s=('s', 'median'), raw=('raw', 'median'), n=('s', 'size'), best=('s', 'min'))
co['round'] = [T[i] for i in co.index]; print(co.round(3).to_string())
print('difficulty', pd.Series(d, T).round(3).to_dict())
# model x round interaction: residual variance of model-round means beyond item sampling noise
item = a.assign(r=a.loss - a.groupby('item').loss.transform('mean'))
rr = item.groupby(['fc', 'round']).r.agg(['mean', 'var', 'size']).reset_index()
i, k = rr.fc.map(fi).values, rr['round'].map(ti).values
R = L[i, k] - s[i] - d[k]; multi = P[i].sum(1) > 1
df = 1 - (P[i].sum(1) ** -1.0)
ss = (rr['var'] / rr['size']).values
tau2 = ((R[multi] ** 2) / df[multi]).mean() - ss[multi].mean(); out['tau_model_round'] = float(np.sqrt(max(tau2, 0))); out['se_sampling'] = float(np.sqrt(ss[multi].mean()))
# spread of skill, noise corrected
dg = np.diag(Ni); sig2 = rr['var'].median(); out['sigma_resid'] = float(np.sqrt(sig2)); out['sd_skill'] = float(np.sqrt(max(s.var(ddof=1) - (dg * sig2).mean(), 0)))
# precision: real mask vs coin flip with the same number of answers per model
def pairvar(Ni): dg = np.diag(Ni); return dg[:, None] + dg[None] - 2 * Ni
iu = np.triu_indices(len(F), 1); V = pairvar(Ni)[iu] * sig2
rng = np.random.default_rng(0); tot = int(J.sum()); N2 = np.zeros((len(F), len(F))); pr = W.sum(1) / tot
B = (rng.random((len(F), tot)) < pr[:, None]).astype(np.float32); c = B.sum(0); keep = c > 0; B = B[:, keep]; c = c[keep]
N2 = np.diag(B.sum(1)) - (B / c) @ B.T; V2 = pairvar(np.linalg.pinv(N2.astype(float)))[iu] * sig2
gap = np.abs(first[iu[0]] - first[iu[1]])
out['se_ratio_median'] = float(np.median(np.sqrt(V / V2)))
tb = pd.DataFrame(dict(gap=gap, se=np.sqrt(V), se_mcar=np.sqrt(V2))).groupby(pd.cut(gap, [-1, 0, 4, 9, 19, 50])).median(); print(tb.round(4)); out['se_by_gap'] = {str(k): v for k, v in tb.T.to_dict().items()}
# fragility: cohorts are chained by carry-over models
carry = [(P[:, :t].any(1) & P[:, t:].any(1)).sum() for t in range(1, len(T))]; out['carry'] = dict(zip(T[1:], map(int, carry)))
from scipy.sparse.csgraph import connected_components as cc
order = np.argsort(-P.sum(1)); 
for m in (0, 5, 10, 20, 40):
    Q = np.delete(P, order[:m], 0).astype(int); out[f'components_drop{m}'] = int(cc(Q @ Q.T)[0])
print(json.dumps(out, default=str, indent=1))
pd.DataFrame(dict(fc=F, first=[T[x] for x in first], last=[T[x] for x in last], rounds=P.sum(1), fe=s, raw=raw, n=W.sum(1))).to_csv(OUT + '_models.csv', index=False)
pd.DataFrame(dict(round=T, difficulty=d, models=P.sum(0), items=J)).to_csv(OUT + '_rounds.csv', index=False)
json.dump(out, open(OUT + '.json', 'w'), default=str)
