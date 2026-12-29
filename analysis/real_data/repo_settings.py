"""The repository's own forecasters and methods, scored under the REAL participation mask, adding one real feature at a time.
Usage: python repo_settings.py D/matrix.npz D/skill_rounds.csv out.csv reps [events_per_round]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
import numpy as np, pandas as pd
from multiprocessing import Pool
from forecast_eval.contracts import ObservedForecasts
from forecast_eval.methods.registry import make_method
z = np.load(sys.argv[1], allow_pickle=True); REAL = z['P']; REPS = int(sys.argv[4]); K = int(sys.argv[5]) if len(sys.argv) > 5 else 200
DIFF = pd.read_csv(sys.argv[2]).iloc[:, 1].to_numpy() if len(sys.argv) else None
N, R = REAL.shape; J = R * K; RND = np.repeat(np.arange(R), K); FIRST = REAL.argmax(1)
METHODS = ['mean_brier', 'peer_brier', 'market_relative_brier', 'fixed_effects_brier']

def specialists(rng, n, corr):
    """Same ranges as configs/core: home error .015 to .0875, away error +.06 or +.025, topics alternate."""
    home = .015 + .0725 * np.arange(n) / (n - 1); extra = np.where(np.arange(n) // 2 % 2 == 0, .06, .025); odd = np.arange(n) % 2 == 1
    a, b = np.where(odd, home + extra, home), np.where(odd, home, home + extra)
    if corr:   # smaller home advantage: topic skills agree more, as in the real matrix
        a, b = np.where(odd, home + extra * corr, home), np.where(odd, home, home + extra * corr)
    return a, b

def world(seed, mask='real', harder=False, newer=False, mix=False, adv=0):
    rng = np.random.default_rng([11, seed]); a, b = specialists(rng, N, adv); perm = rng.permutation(N); a, b = a[perm], b[perm]
    risk0 = (a ** 2 + b ** 2) / 2
    if newer:    # lower risk goes with later entry, Spearman about -.56 as measured
        zf = FIRST.argsort(kind='stable').argsort() / N; key = zf - zf.mean(); key = -.60 * key / key.std() + .80 * rng.normal(size=N)
        order = np.argsort(np.argsort(key)); s = np.argsort(risk0); a, b = a[s][order], b[s][order]
    u = rng.random(J); sg = rng.choice([-1., 1.], J)
    if harder:   # event noise p(1-p) follows the measured round difficulty
        ms = np.clip(.25 - (DIFF - .006), .002, .12)[RND]; hi = np.where(ms <= .35 ** 2 / 3, np.sqrt(3 * ms), .35)
        lo = np.where(ms <= .35 ** 2 / 3, 0, (-.35 + np.sqrt(np.maximum(.35 ** 2 - 4 * (.35 ** 2 - 3 * ms), 0))) / 2); p = .5 + sg * (lo + (hi - lo) * u)
    else: p = .2 + .6 * u
    share = np.full(J, .5) if not mix else np.where(RND >= R - 5, .3, .7); topic = rng.random(J) < share
    eps = np.where(topic, a[:, None], b[:, None]); q = p + eps * rng.choice([-1., 1.], (N, J))
    P = REAL[:, RND]
    if mask == 'mcar':
        P = rng.random((N, J)) < REAL.mean(1)[:, None]
    m = p + .1 * rng.choice([-1., 1.], J); y = rng.binomial(1, p).astype(float)
    risk = ((q - p) ** 2).mean(1)
    return a, b, p, q, P, m, y, risk, topic

STEPS = [('mcar', dict(mask='mcar')), ('real mask', {}), ('+harder', dict(harder=True)), ('+newer', dict(newer=True)), ('+both', dict(harder=True, newer=True)),
         ('mcar+both', dict(mask='mcar', harder=True, newer=True)), ('+both+mix', dict(harder=True, newer=True, mix=True)), ('+both+mix, mild', dict(harder=True, newer=True, mix=True, adv=.35))]
IU = np.triu_indices(N, 1); SH = ((REAL.astype(float) @ REAL.T) > 0)[IU]
def acc(score, risk):
    g = (score[IU[0]] - score[IU[1]]) * (risk[IU[1]] - risk[IU[0]]); ok = np.where(g > 0, 1., np.where(g == 0, .5, 0.)); ok[~np.isfinite(g)] = np.nan
    return np.nanmean(ok), np.nanmean(ok[SH]), np.nanmean(ok[~SH]), np.isfinite(g).mean()
def job(t):
    seed, k = t; name, kw = STEPS[k]; a, b, p, q, P, m, y, risk, topic = world(seed, **kw); X = np.where(P, q, np.nan)
    ids = tuple(f'f{i}' for i in range(N)); D = ObservedForecasts(ids, tuple(f'e{j}' for j in range(J)), X, y, m, None); out = []
    for me in METHODS: out.append((name, seed, me, *acc(np.asarray(make_method(me).fit(D)._result.scores), risk)))
    if 'mix' in name:  # fixed effects inside each topic, weighted by the panel's topic shares
        s = 0
        for T in (topic, ~topic): s = s + T.mean() * np.asarray(make_method('fixed_effects_brier').fit(ObservedForecasts(ids, tuple(f'e{j}' for j in np.where(T)[0]), X[:, T], y[T], m[T], None))._result.scores)
        out.append((name, seed, 'fe_by_topic', *acc(s, risk)))
    return out
if __name__ == '__main__':
    with Pool(4) as pool: r = [x for o in pool.imap_unordered(job, [(s, k) for s in range(REPS) for k in range(len(STEPS))]) for x in o]
    r = pd.DataFrame(r, columns='setting seed method all share none ident'.split()); r.to_csv(sys.argv[3], index=False)
    g = r.groupby(['setting', 'method'], sort=False)[['all', 'share', 'none', 'ident']].agg(['mean', 'sem']); print((g * 100).round(1).to_string())
