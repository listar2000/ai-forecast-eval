"""A forecasting world with switches: start from a textbook simulation, add one real-data feature at a time.
Shared by fit_world.py (moment matching) and ablation.py (method comparison)."""
import numpy as np
from scipy.special import expit, logit

FIT = dict(a=.45, b=.75, sig=.35, sig_sd=.8, q_sd=1.0, rho=.45)   # overwritten by fit_world.py output

def fingerprint(q, y, p=None):
    """Statistics that can be computed on real forecasts and on simulated ones alike (complete block)."""
    L = (q - y) ** 2; n, J = L.shape
    rm, cm, gm = L.mean(1), L.mean(0), L.mean(); res = L - rm[:, None] - cm + gm
    vr = (res ** 2).sum() / ((n - 1) * (J - 1)); vq = max(cm.var(ddof=1) - vr / n, 0); vf = max(rm.var(ddof=1) - vr / J, 0)
    i, k = np.triu_indices(n, 1); tot = vq + vf + vr
    med = np.median(q, 0); d = np.abs(q - med)
    return dict(brier=np.median(rm), share_question=vq / tot, share_forecaster=vf / tot, share_rest=vr / tot,
                sd_skill=np.sqrt(vf), sd_gap=np.median((L[i] - L[k]).std(1, ddof=1)), extreme=((q < .2) | (q > .8)).mean(),
                dev50=np.median(d), dev90=np.quantile(d, .9), dev99=np.quantile(d, .99),
                top10=np.sort((d ** 2).mean(0))[::-1][:max(1, J // 10)].sum() / max((d ** 2).mean(0).sum(), 1e-12))

def world(rng, n=30, J=1000, rounds=20, real_errors=False, shared=False, batches=False, drift=False, newer_better=False,
          density=.5, fit=FIT):
    f = {**FIT, **fit}
    r = np.repeat(np.arange(rounds), J // rounds)
    skill = rng.permutation(n)                       # 0 = best
    late = np.zeros(J)
    if drift:                                        # the last quarter of the rounds asks harder questions
        late = (r >= .75 * rounds).astype(float)
    if real_errors:
        p = rng.beta(f['a'], f['b'], J); p = np.where(late == 1, rng.beta(.9, 1.35, J), p); p = np.clip(p, .003, .997)
        z = rng.normal(size=n); z = np.sort(z)[skill]; sig = f['sig'] * np.exp(f['sig_sd'] * z)
        sj = np.exp(f['q_sd'] * rng.normal(size=J)); rho = f['rho'] if shared else 0.
        e = np.sqrt(rho) * rng.normal(size=J) + np.sqrt(1 - rho) * rng.normal(size=(n, J))
        q = expit(logit(p) + sig[:, None] * sj * e)
        m = expit(logit(p) + .5 * f['sig'] * sj * rng.normal(size=J))
    else:
        p = rng.uniform(.2, .8, J); p = np.where(late == 1, rng.uniform(.35, .65, J), p)
        eps = (.005 * np.arange(n))[skill]
        s = rng.choice([-1., 1.], (n, J))
        if shared:                                   # sign shared with the crowd with probability sqrt(rho)
            s = np.where(rng.random((n, J)) < np.sqrt(f['rho']), rng.choice([-1., 1.], J), s)
        q = p + eps[:, None] * s; m = p + .1 * rng.choice([-1., 1.], J)
    # every forecaster is active for a window of rounds; windows can start before or end after the study
    life = max(1, round(density * rounds)); start = np.sort(rng.integers(-life + 2, rounds - 1, n))
    order = np.arange(n)                             # entry position of each forecaster, unrelated to skill (labels are shuffled)
    if newer_better:                                 # better forecasters enter later: Spearman about -0.56 with loss
        order = np.argsort(np.argsort(-.56 * (skill - skill.mean()) / skill.std() + .83 * rng.normal(size=n)))
    start = start[order]
    mask = (r >= start[:, None]) & (r < (start + life)[:, None])
    if not batches:                                  # coin flips: same number of answers per forecaster, spread at random
        mask = np.stack([rng.permutation(row) for row in mask])
    y = rng.binomial(1, p).astype(float); risk = ((q - p) ** 2).mean(1)
    return dict(q=q, y=y, p=p, m=m, mask=mask, risk=risk, round=r, start=start, skill=skill)
