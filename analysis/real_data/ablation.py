"""Which real-data features change the ranking of ranking methods? Uses the repo's own method implementations."""
import sys, json, numpy as np, pandas as pd
from multiprocessing import Pool
from scipy.stats import spearmanr
sys.path.insert(0, __file__.rsplit('/', 1)[0]); sys.path.insert(0, __file__.rsplit('/analysis', 1)[0] + '/src')
from worlds import world
from forecast_eval.contracts import ObservedForecasts
from forecast_eval.methods.registry import METHODS
FITFILE, OUT = sys.argv[1], sys.argv[2]; REPS = int(sys.argv[3]) if len(sys.argv) > 3 else 400
FIT = json.load(open(FITFILE))['fit']
M = ['mean_brier', 'market_relative_brier', 'peer_brier', 'fixed_effects_brier']
E = dict(real_errors=True); S = dict(E, shared=True)
SC = {'textbook': {}, 'batches only': dict(batches=True), 'realistic errors': E, '+ shared errors': S,
      '+ batches': dict(S, batches=True), '+ harder later': dict(S, batches=True, drift=True),
      '+ newer is better': dict(S, batches=True, drift=True, newer_better=True),
      'coin flips, harder later': dict(S, drift=True), 'batches, newer better, no drift': dict(S, batches=True, newer_better=True),
      'realistic errors, complete': 'complete', 'textbook, complete': 'complete0'}
def job(a):
    name, rep = a; kw = SC[name]; full = isinstance(kw, str); kw = ({'complete': S, 'complete0': {}}[kw] if full else kw)
    w = world(np.random.default_rng([rep, 7]), fit=FIT, **kw); mask = np.ones_like(w['mask']) if full else w['mask']
    n, J = mask.shape; used = mask.any(0)
    d = ObservedForecasts([str(i) for i in range(n)], [str(j) for j in range(used.sum())], np.where(mask, w['q'], np.nan)[:, used], w['y'][used], np.clip(w['m'], 0, 1)[used])
    i, k = np.triu_indices(n, 1); t = np.sign(w['risk'][k] - w['risk'][i]); o = dict(name=name, rep=rep, ent=spearmanr(w['start'], w['risk'])[0], dens=mask.mean())
    for m in M:
        s = METHODS[m]().fit(d).result().scores; g = s[i] - s[k]; o[m] = np.where(np.isnan(g) | (g == 0), .5, np.sign(g) == t).mean(); o[m + '_top'] = float(np.nanargmax(s) == w['risk'].argmin()) if np.isfinite(s).any() else 0.
    return o
if __name__ == '__main__':
    with Pool(4) as p: R = pd.DataFrame(p.map(job, [(s, r) for s in SC for r in range(REPS)], 20))
    R.to_parquet(OUT); g = R.groupby('name', sort=False); t = g.mean().drop(columns='rep'); pd.set_option('display.width', 220)
    print(t.round(3).to_string()); print((g[M].std() / np.sqrt(REPS)).round(4).to_string())
