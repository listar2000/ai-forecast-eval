"""Which leaderboard formula best predicts head-to-head results on a round it never saw? (real data only)
Leave one ForecastBench round out, score every model on the other rounds, then check each pair on the held-out round.
Pass 'past' as a third argument to train on earlier rounds only."""
import sys, numpy as np, pandas as pd
PANEL, OUT = sys.argv[1], sys.argv[2]; PAST = 'past' in sys.argv[3:]
a = pd.read_parquet(PANEL)
for c in ('fc', 'round', 'item', 'model', 'source', 'id'): a[c] = a[c].astype(str)
REF = a[a.model == 'Naive Forecaster'][['item', 'loss']].rename(columns={'loss': 'ref'})
a = a[~a.bot].merge(REF, on='item')
bad = a.groupby(['fc', 'round']).imputed.transform('mean') > .05   # drop model-rounds that mostly did not answer
a = a[~bad]

def run(x, label):
    x = x.assign(im=x.loss - x.groupby('item').loss.transform('mean'), rf=x.loss - x.ref)
    fcs = sorted(x.fc.unique()); T = sorted(x['round'].unique())
    fi = {f: i for i, f in enumerate(fcs)}; ti = {t: i for i, t in enumerate(T)}
    n, K = len(fcs), len(T)
    g = x.groupby(['fc', 'round'])[['loss', 'im', 'rf']].mean().reset_index()
    J = x.groupby('round').item.nunique().reindex(T).values.astype(float)
    A = {c: np.full((n, K), np.nan) for c in ('loss', 'im', 'rf')}
    for c in A: A[c][g.fc.map(fi), g['round'].map(ti)] = g[c]
    P = np.isfinite(A['loss'])
    qid = x.drop_duplicates('item').assign(q=lambda v: v.source + v.id).set_index('item').q
    rows = []
    for t in range(K):
        tr = (np.arange(K) < t) if PAST else (np.arange(K) != t)
        if not tr.any(): continue
        W = P[:, tr] * J[tr]
        w = W.sum(1); ok = P[:, t] & (w > 0)
        avg = lambda M: np.nansum(np.nan_to_num(M[:, tr]) * W, 1) / np.where(w > 0, w, 1)
        S = {'mean_brier': avg(A['loss']), 'peer': avg(A['im']), 'reference': avg(A['rf'])}
        # two-way fixed effects = WLS on model-round means (coverage inside a round is complete)
        act = w > 0; L = np.nan_to_num(A['loss'][:, tr])[act]; w_ = W[act]
        ct = w_.sum(0); keep = ct > 0; w_, L, ct = w_[:, keep], L[:, keep], ct[keep]
        N = np.diag(w_.sum(1)) - (w_ / ct) @ w_.T
        rhs = (w_ * L).sum(1) - w_ @ ((w_ * L).sum(0) / ct)
        fe = np.full(n, np.nan); fe[act] = np.linalg.lstsq(N, rhs, rcond=None)[0]; S['fixed_effects'] = fe
        z = x[x['round'] == T[t]].pivot(index='fc', columns='item', values='loss')
        z = z.loc[[f for f in z.index if ok[fi[f]]]]
        if len(z) < 2: continue
        idx = z.index.map(fi).values; V = z.values.astype(np.float32)
        cl = pd.factorize(qid.loc[z.columns])[0]
        i, k = np.triu_indices(len(z), 1)
        D = V[i] - V[k]; d = D.mean(1)
        # a question scored at three horizons is one cluster, not three independent results
        Z = np.eye(cl.max() + 1, dtype=np.float32)[cl]; se = np.sqrt((((D - d[:, None]) @ Z) ** 2).sum(1)) / D.shape[1]
        both = (P[idx[i]][:, tr] & P[idx[k]][:, tr]).sum(1); un = (P[idx[i]][:, tr] | P[idx[k]][:, tr]).sum(1)
        r = pd.DataFrame(dict(t=T[t], i=idx[i], k=idx[k], d=d, z=d / np.where(se > 0, se, np.nan), shared=both, jac=both / un))
        for m, s in S.items(): r[m] = s[idx[i]] - s[idx[k]]
        rows.append(r)
    r = pd.concat(rows); r['label'] = label
    return r
R = pd.concat([run(a, 'all'), run(a[a.market], 'market'), run(a[~a.market], 'dataset')])
R.to_parquet(OUT)
