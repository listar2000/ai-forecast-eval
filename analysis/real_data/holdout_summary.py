import sys, json, numpy as np, pandas as pd
D = sys.argv[1]; M = ['mean_brier', 'peer', 'reference', 'fixed_effects']; o = {}
for tag, f in (('loo', 'holdout'), ('past', 'holdout_past')):
    R = pd.read_parquet(f'{D}/{f}.parquet'); R = R[R.fixed_effects.notna() & (R.z.abs() > 2)]
    for lab, r in R.groupby('label'):
        C = pd.DataFrame({m: np.where(r[m] == 0, .5, np.sign(r[m]) == np.sign(r.d)) for m in M}).assign(t=r.t.values, jac=r.jac.values, shared=r.shared.values)
        g = C.groupby('t')[M].mean(); n = C.groupby('t').size(); late = g.index >= '2026-10'
        se = lambda d: float(d.std(ddof=1) / np.sqrt(len(d)))
        o[f'{tag}_{lab}'] = dict(n=len(C), pooled=C[M].mean().to_dict(), by_round=g.mean().to_dict(), early=g[~late].mean().to_dict(), late=g[late].mean().to_dict(), n_late=int(n[late].sum()), n_early=int(n[~late].sum()),
            fe_minus_peer=[float((g.fixed_effects - g.peer).mean()), se(g.fixed_effects - g.peer)], fe_minus_mean=[float((g.fixed_effects - g.mean_brier).mean()), se(g.fixed_effects - g.mean_brier)],
            overlap={k: {**C[(C.jac > a) & (C.jac <= b)][M].mean().to_dict(), 'n': int(((C.jac > a) & (C.jac <= b)).sum())} for k, a, b in (('none', -1, 0), ('under a third', 0, 1/3), ('a third to 3/4', 1/3, .75), ('over 3/4', .75, 1))})
        if lab == 'all': o[f'{tag}_series'] = {**{m: g[m].round(3).to_dict() for m in M}, 'n': n.to_dict()}
json.dump(o, open(f'{D}/holdout.json', 'w'), indent=1)
for k in ('loo_all', 'past_all', 'loo_market', 'loo_dataset'): print(k, json.dumps(o[k]))
