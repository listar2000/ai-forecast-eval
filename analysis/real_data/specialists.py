"""Do real forecasters have a stronger topic? Persistent skill per topic, noise removed by splitting ROUNDS in halves.
Same calculation on the repository's own 30 forecasters. Usage: python -I specialists.py D/panel.parquet out.json"""
import sys, json
import numpy as np, pandas as pd
from scipy.sparse import csr_matrix
d = pd.read_parquet(sys.argv[1], columns=['fc', 'item', 'round', 'source', 'bot', 'imputed', 'loss'])
d = d[~d.bot & ~d.imputed]
d['topic'] = d.source.astype(str).replace({s: 'news questions' for s in ('infer', 'manifold', 'metaculus', 'polymarket', 'kalshi')})
names = {'acled': 'conflict', 'dbnomics': 'weather', 'fred': 'economy', 'wikipedia': 'records', 'yfinance': 'stocks', 'serpapi': 'search trends'}
d['topic'] = d.topic.replace(names); d['fc'] = d.fc.astype(str); d['round'] = d['round'].astype(str)
g = d.groupby(['fc', 'round', 'topic']).loss.agg(['mean', 'size']).reset_index()
TOP = ['conflict', 'weather', 'economy', 'records', 'stocks', 'news questions']
MIN = int(sys.argv[3]) if len(sys.argv) > 3 else 4
R = sorted(g['round'].unique()); F = sorted(g.fc.unique()); k = g.groupby('fc')['round'].nunique()
rk = {f: {r: i for i, r in enumerate(sorted(x))} for f, x in g.groupby('fc')['round'].unique().items()}
half = np.array([rk[f][r] % 2 for f, r in zip(g.fc, g['round'])])

def fe(x):
    """forecaster effects after removing a round effect inside one topic (all questions in a round are answered together)"""
    W = x.pivot_table(index='fc', columns='round', values='size', aggfunc='sum', fill_value=0).to_numpy(float)
    L = x.assign(t=x['mean'] * x['size']).pivot_table(index='fc', columns='round', values='t', aggfunc='sum', fill_value=0).to_numpy(float)
    ct = W.sum(0); N = np.diag(W.sum(1)) - (W / ct) @ W.T; s = np.linalg.pinv(N) @ (L.sum(1) - W @ (L.sum(0) / ct))
    return pd.Series(s, sorted(x.fc.unique()))
keep = k[k >= MIN].index
E = {h: pd.DataFrame({t: fe(g[(g.topic == t)].assign(fc=lambda x: x.fc + '|' + pd.Series(half, g.index)[x.index].astype(str))) for t in TOP}) for h in (0,)}[0]
A = E[E.index.str.endswith('|0')].rename(index=lambda s: s[:-2]).reindex(keep); B = E[E.index.str.endswith('|1')].rename(index=lambda s: s[:-2]).reindex(keep)
ok = A.notna().all(axis=1) & B.notna().all(axis=1); A, B = A[ok], B[ok]
def summary(A, B):
    Ac, Bc = A - A.mean(), B - B.mean(); n = len(A)
    S = (Ac.T.to_numpy() @ Bc.to_numpy()) / (n - 1); S = (S + S.T) / 2
    v = np.diag(S); off = S[~np.eye(len(S), dtype=bool)].mean()
    sd = np.sqrt(np.maximum(v, 1e-12)); C = S / np.outer(sd, sd)
    return S, C, off / v.mean()
S, C, share = summary(A, B); rng = np.random.default_rng(0); bs = []
fam = np.array([f.split(' / ')[1][:12] for f in A.index]); uf = np.unique(fam)
for _ in range(500):
    i = np.concatenate([np.where(fam == u)[0] for u in rng.choice(uf, len(uf))]); bs.append(summary(A.iloc[i], B.iloc[i])[2])
print('forecasters', len(A), 'families', len(uf)); print('reliability', {t: round(float(np.corrcoef(A[t], B[t])[0, 1]), 2) for t in TOP})
print('skill sd', dict(zip(TOP, np.sqrt(np.diag(S)).round(4)))); print(pd.DataFrame(C, TOP, TOP).round(2)); print('shared share', share, np.percentile(bs, [2.5, 97.5]))
print('drop stocks', summary(A.drop(columns='stocks'), B.drop(columns='stocks'))[2])
# split by whether run was given extra info: names with freeze
fz = np.array(['freeze' in f for f in A.index]); print('freeze share', fz.mean())
for nm, m in (('freeze', fz), ('plain', ~fz)): print(nm, m.sum(), summary(A[m], B[m])[2], pd.DataFrame(summary(A[m], B[m])[1], TOP, TOP).round(2).to_string())
# the repository's 30 forecasters
a = np.array([0.015, 0.0775, 0.02, 0.0475, 0.025, 0.0875, 0.03, 0.0575, 0.035, 0.0975, 0.04, 0.0675, 0.045, 0.1075, 0.05, 0.0775, 0.055, 0.1175, 0.06, 0.0875, 0.065, 0.1275, 0.07, 0.0975, 0.075, 0.1375, 0.08, 0.1075, 0.085, 0.1475])
b = np.array([0.075, 0.0175, 0.045, 0.0225, 0.085, 0.0275, 0.055, 0.0325, 0.095, 0.0375, 0.065, 0.0425, 0.105, 0.0475, 0.075, 0.0525, 0.115, 0.0575, 0.085, 0.0625, 0.125, 0.0675, 0.095, 0.0725, 0.135, 0.0775, 0.105, 0.0825, 0.145, 0.0875])
X = pd.DataFrame({'A': a ** 2, 'B': b ** 2}); Sr, Cr, shr = summary(X, X); print('repo corr', Cr[0, 1], 'share', shr, 'sd', np.sqrt(np.diag(Sr)))
half1 = (A + B) / 2
json.dump(dict(n=len(A), topics=TOP, corr=C.tolist(), sd=np.sqrt(np.diag(S)).tolist(), shared=share, shared_ci=np.percentile(bs, [2.5, 97.5]).tolist(), repo_corr=Cr[0, 1], repo_shared=shr,
     repo_a=a.tolist(), repo_b=b.tolist(), fc=list(A.index), eff=half1.round(5).to_numpy().tolist()), open(sys.argv[2], 'w'), default=float)
