import numpy as np
from scipy.sparse.csgraph import connected_components

from ..contracts import RankingResult
from .base import RankingMethod


class FixedEffectsBrier(RankingMethod):
    """Dataset-question OLS adjustment from the ForecastBench ranking supplement."""

    def fit(self, data):
        self._result = None
        observed = np.isfinite(data.forecasts)
        counts = observed.sum(axis=1)
        active = counts > 0
        scores = np.full(len(counts), np.nan)
        # Omit empty rows/events. Singleton events anchor the score level but
        # contribute no information about differences between forecasters.
        used = observed.any(axis=0)
        mask = observed[active][:, used].astype(float)
        sizes = mask.sum(axis=0)
        weights = mask / sizes
        shared = weights @ mask.T
        components = connected_components(shared, directed=False, return_labels=False)
        if components == 1:
            loss = np.nan_to_num((data.forecasts[active][:, used] - data.outcomes[used]) ** 2)
            event_mean = loss.sum(axis=0) / sizes
            # Profile out each event's intercept. Fix the first active effect
            # at zero to solve the remaining (identified) loss contrasts.
            normal = np.diag(counts[active]) - shared
            rhs = loss.sum(axis=1) - mask @ event_mean
            effects = np.zeros(len(rhs))
            effects[1:] = np.linalg.solve(normal[1:, 1:], rhs[1:])
            event_effects = event_mean - effects @ weights
            # Eq. 2: the always-0.5 reference has adjusted loss 0.25.
            scores[active] = -(effects + event_effects.mean())

        self._result = RankingResult(data.forecaster_ids, scores, {
            'observation_counts': counts.tolist(), 'observed_components': int(components)})
        return self
