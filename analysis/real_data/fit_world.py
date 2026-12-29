"""Moment matching: pick the six generator numbers so simulated panels share the real panels' fingerprint."""
import sys, json, numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from worlds import world, fingerprint
PANEL, OUT = sys.argv[1], sys.argv[2]
KEYS = ['brier', 'share_question', 'sd_gap', 'sd_skill', 'extreme', 'dev50', 'dev90', 'dev99', 'top10']
def real():
    a = pd.read_parquet(PANEL); a = a[~a.bot & a.market]
    for c in ('fc', 'round', 'item'): a[c] = a[c].astype(str)
    a = a[a['round'] >= '2025-10']; a = a[a.groupby(['fc', 'round']).imputed.transform('mean') <= .05]; R = []
    for t, x in a.groupby('round'):
        p = x.pivot(index='fc', columns='item', values='forecast'); y = x.drop_duplicates('item').set_index('item').loc[p.columns].resolved_to.values.astype(float)
        if p.shape[1] >= 40: R.append({**fingerprint(p.values.astype(float), y), 'round': t})
    return pd.DataFrame(R).set_index('round')
def sim(f, reps=4, seed=0, **k):
    rng = np.random.default_rng(seed); return pd.DataFrame([(lambda w: fingerprint(w['q'], w['y']))(world(rng, J=400, real_errors=True, shared=True, fit=f, **k)) for _ in range(reps)]).mean()
def job(a):
    f, tgt, sc = a; s = sim(f); return float((((s[KEYS] - tgt[KEYS]) / sc[KEYS]) ** 2).sum()), f
if __name__ == '__main__':
    R = real(); tgt, sc = R.median(), R.std(); rng = np.random.default_rng(1); best = None
    with Pool(4) as pool:
        lo = dict(a=.2, b=.3, sig=.1, sig_sd=.1, q_sd=.3, rho=.45); hi = dict(a=1.2, b=1.8, sig=1., sig_sd=1.2, q_sd=1.8, rho=.45)
        for stage in range(3):
            c = [{k: float(rng.uniform(lo[k], hi[k])) for k in lo} for _ in range(500)]
            res = sorted(pool.map(job, [(f, tgt, sc) for f in c], 8), key=lambda z: z[0])
            top = pd.DataFrame([f for _, f in res[:25]]); lo, hi = top.quantile(.05).to_dict(), top.quantile(.95).to_dict(); lo['rho'] = hi['rho'] = .45
            if best is None or res[0][0] < best[0]: best = res[0]
    f = best[1]; rng = np.random.default_rng(5)
    tb = pd.DataFrame([(lambda w: fingerprint(w['q'], w['y']))(world(rng)) for _ in range(30)]).mean()
    t = pd.DataFrame(dict(real=tgt, lo=R.quantile(.1), hi=R.quantile(.9), textbook=tb, calibrated=sim(f, 30, 9)))
    print(best); print(t.round(3)); json.dump(dict(fit=f, loss=best[0], table=t.to_dict()), open(OUT, 'w'))
