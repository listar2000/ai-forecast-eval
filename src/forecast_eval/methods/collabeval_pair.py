"""CollabEval Algorithm 4, using left-minus-right loss throughout."""
from statistics import NormalDist

import numpy as np

from ..contracts import PairwiseLossGap


def estimate_gap(ids, loss, prediction, confidence):
    left, right = loss
    # Subtracting a constant preserves every control and makes a constant row exactly zero.
    x, y = prediction - prediction[:, :1]
    a, b = np.isfinite(left), np.isfinite(right)
    both = a & b
    n, m, overlap = int(a.sum()), int(b.sum()), int(both.sum())
    N = len(x)
    if min(n, m) < 2:
        return PairwiseLossGap(*ids, np.nan, np.nan, np.nan, confidence, overlap)

    def cov(v, w):
        return np.cov(v, w)[0, 1]

    # The shared-event term is present even when the two models' budgets differ.
    joint = overlap/(n*m)
    g1, g2, g12 = 1/n - 1/N, 1/m - 1/N, joint - 1/N
    cross = -g12 * cov(x, y)
    Q = np.array([[g1*x.var(ddof=1), cross], [cross, g2*y.var(ddof=1)]])
    u = np.array([g1*cov(x[a], left[a]) - g12*cov(x[b], right[b]),
                  g2*cov(y[b], right[b]) - g12*cov(y[a], left[a])])
    weights = np.linalg.pinv(Q, hermitian=True) @ u
    observed_gap = left[a].mean() - right[b].mean()
    controls = [x[a].mean() - x.mean(), y.mean() - y[b].mean()]
    gap = observed_gap - weights @ controls
    shared_cov = cov(left[both], right[both]) if overlap > 1 else 0.
    variance = left[a].var(ddof=1)/n + right[b].var(ddof=1)/m - 2*joint*shared_cov
    radius = NormalDist().inv_cdf((1 + confidence)/2) * np.sqrt(max(0., variance - weights @ u))
    return PairwiseLossGap(*ids, gap, gap - radius, gap + radius, confidence, overlap)
