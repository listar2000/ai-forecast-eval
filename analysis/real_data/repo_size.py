"""Same idea at the size of configs/core: 30 forecasters, 1,000 events, 50% density, 200 runs, repository forecasters and methods.
Usage: python repo_size.py out.csv reps"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT / 'src'))
import numpy as np, pandas as pd, yaml
from multiprocessing import Pool
from forecast_eval.contracts import ObservedForecasts
from forecast_eval.methods.registry import make_method
from forecast_eval.evaluation.ranking import ranking_metrics
C = yaml.safe_load(open(ROOT / 'configs/core/mcar.yaml'))['simulation']['forecasters']; A, B = np.array(C['epsilons']), np.array(C['second_domain_epsilons'])
N, J, R, LIFE = 30, 1000, 20, 10; RND = np.repeat(np.arange(R), J // R); METHODS = ['mean_brier', 'peer_brier', 'market_relative_brier', 'fixed_effects_brier']
STEPS = {'coin flips': {}, 'rounds': dict(rounds=1), 'rounds+harder': dict(rounds=1, harder=1), 'rounds+newer': dict(rounds=1, newer=1), 'rounds+both': dict(rounds=1, harder=1, newer=1), 'coin flips+both': dict(harder=1, newer=1), 'repo staggered order': dict(rounds=1, oldbest=1)}
def job(t):
    seed, name = t; kw = STEPS[name]; rng = np.random.default_rng([5, seed]); risk0 = A ** 2 + B ** 2
    entry = np.empty(N, int); k = rng.normal(size=N)
    if kw.get('newer'): r = risk0.argsort().argsort(); k = -.6 * (r - r.mean()) / r.std() + .8 * k
    if kw.get('oldbest'): k = risk0
    entry[np.argsort(k)] = np.rint(np.linspace(0, R - LIFE, N)).astype(int)
    u = rng.random(J); p = .2 + .6 * u
    if kw.get('harder'): p = np.where(RND >= .75 * R, .35 + .3 * u, p)     # last quarter: events nearer to 50%, +.02 Brier
    topic = rng.permutation(J) >= J // 2; q = p + np.where(topic, B[:, None], A[:, None]) * rng.choice([-1., 1.], (N, J))
    M = (RND >= entry[:, None]) & (RND < entry[:, None] + LIFE) if kw.get('rounds') else rng.random((N, J)) < .5
    D = ObservedForecasts(tuple(map(str, range(N))), tuple(map(str, range(J))), np.where(M, q, np.nan), rng.binomial(1, p).astype(float), p + .1 * rng.choice([-1., 1.], J), None); risk = ((q - p) ** 2).mean(1)
    return [(name, seed, m, *[ranking_metrics(make_method(m).fit(D).result().scores, risk)[x] for x in ('pairwise_accuracy', 'best_selection')]) for m in METHODS]
if __name__ == '__main__':
    with Pool(4) as pool: r = [x for o in pool.imap_unordered(job, [(s, n) for n in STEPS for s in range(int(sys.argv[2]))]) for x in o]
    r = pd.DataFrame(r, columns='setting seed method pairs best'.split()); r.to_csv(sys.argv[1], index=False)
    print((r.pivot_table(index='setting', columns='method', values='pairs', sort=False) * 100).round(1)); print((r.groupby(['setting', 'method'], sort=False).pairs.sem() * 100).max())
