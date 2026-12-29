"""Does the ablation's conclusion survive other parameter values? Halve/double each fitted number, and vary the shared-error level."""
import sys, json, numpy as np, pandas as pd
from multiprocessing import Pool
sys.argv = [sys.argv[0], sys.argv[1], '/dev/null', '100'] + sys.argv[2:]
import ablation as A
base = dict(A.FIT); V = {'fitted': {}}
for k in ('sig', 'sig_sd', 'q_sd'):
    for m in (.6, 1.5): V[f'{k} x{m}'] = {k: base[k] * m}
V |= {'rho 0': dict(rho=0.), 'rho 0.7': dict(rho=.7), 'p uniform': dict(a=1., b=1.)}
def job(z):
    v, s, r = z; A.FIT.clear(); A.FIT.update(base); A.FIT.update(V[v]); return dict(v=v, **A.job((s, r)))
if __name__ == '__main__':
    with Pool(4) as p: R = pd.DataFrame(p.map(job, [(v, s, r) for v in V for s in ('+ shared errors', '+ newer is better') for r in range(150)], 20))
    t = R.groupby(['v', 'name'], sort=False)[A.M].mean().unstack(); print(t.round(3).to_string())
