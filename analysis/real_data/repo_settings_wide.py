"""repo_settings.py again, but each forecaster keeps the skill measured on the real data (log-odds errors, real spread and real entry date).
Usage: python repo_settings_wide.py D/matrix.npz D/skill_rounds.csv out.csv reps events_per_round D/skill_models.csv"""
import sys
import repo_settings as rs
import numpy as np, pandas as pd
from multiprocessing import Pool
from scipy.special import expit, logit
N, R, K, J, RND = rs.N, rs.R, rs.K, rs.J, rs.RND
m = pd.read_csv(sys.argv[6]); T = list(pd.read_csv(sys.argv[2])['round'].astype(str)); fe = m.fe.to_numpy(); first = m['first'].astype(str).map({t: i for i, t in enumerate(T)}).to_numpy()
# measured skill per real entry round; the few forecasters without a fit draw from their entry round's neighbours
rng0 = np.random.default_rng(0); SK = np.array([rng0.choice(fe[np.abs(first - f) <= 1]) if (np.abs(first - f) <= 1).any() else np.median(fe) for f in rs.FIRST])
RISK = np.clip(SK - np.percentile(fe, 1) + .004, .002, .12)
def p_draw(rng, diff):
    ms = np.clip(.25 - (diff - np.median(RISK)), .002, .2); B = .48; flat = ms <= B * B / 3
    hi = np.where(flat, np.sqrt(3 * ms), B); lo = np.where(flat, 0, (-B + np.sqrt(np.maximum(B * B - 4 * (B * B - 3 * ms), 0))) / 2)
    return .5 + rng.choice([-1., 1.], len(diff)) * (lo + (hi - lo) * rng.random(len(diff)))
def job(t):
    seed, mask, time = t; rng = np.random.default_rng([13, seed]); diff = rs.DIFF[RND] if time else np.full(J, rs.DIFF.mean())
    p = p_draw(rng, diff); target = RISK if time else rng.permutation(RISK)
    grid = np.geomspace(.02, 4, 40); z = rng.normal(size=(J,)); g = np.array([((expit(logit(p) + s * z) - p) ** 2).mean() for s in grid]); sig = np.interp(target, g, grid)
    q = expit(logit(p) + sig[:, None] * rng.normal(size=(N, J))); P = rs.REAL[:, RND] if mask == 'real' else rng.random((N, J)) < rs.REAL.mean(1)[:, None]
    y = rng.binomial(1, p).astype(float); D = rs.ObservedForecasts(tuple(map(str, range(N))), tuple(map(str, range(J))), np.where(P, q, np.nan), y); risk = ((q - p) ** 2).mean(1)
    return [(mask, time, seed, me, *rs.acc(np.asarray(rs.make_method(me).fit(D).result().scores), risk)) for me in ('mean_brier', 'peer_brier', 'fixed_effects_brier')]
if __name__ == '__main__':
    print('risk quantiles', np.percentile(RISK, [5, 25, 50, 75, 95]).round(4))
    with Pool(4) as pool: r = [x for o in pool.imap_unordered(job, [(s, k, t) for s in range(int(sys.argv[4])) for k, t in (('mcar', 0), ('real', 0), ('real', 1), ('mcar', 1))]) for x in o]
    r = pd.DataFrame(r, columns='mask time seed method all share none ident'.split()); r.to_csv(sys.argv[3], index=False); print((r.groupby(['mask', 'time', 'method'])[['all', 'share', 'none']].agg(['mean', 'sem']) * 100).round(1).to_string())
