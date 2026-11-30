"""CollabEval, Fisch et al. (2026), Appendix D, Algorithms 1–3."""
from statistics import NormalDist

import numpy as np

from ..contracts import RankingResult
from .base import RankingMethod
from .collabeval_pair import estimate_gap


def _complete(loss, observed):
    """HardImpute with row-mean initialization and the published rank schedule."""
    counts = observed.sum(axis=1)
    means = np.divide(np.where(observed, loss, 0).sum(axis=1), counts,
                      out=np.zeros(len(counts)), where=counts > 0)
    fit = np.where(observed, loss, means[:, None])
    for rank in (1, 2, 4, 8, 16, 16, 16, 16):
        if rank >= min(fit.shape):
            break  # Full-rank reconstruction leaves the remaining iterates unchanged.
        u, s, vt = np.linalg.svd(fit, full_matrices=False)
        reconstruction = (u[:, :rank] * s[:rank]) @ vt[:rank]
        fit = np.where(observed, loss, reconstruction)
    return fit


def cross_predictions(targets, anchors, folds, rng):
    loss = np.vstack([targets, anchors])
    observed = np.isfinite(loss)
    n = len(targets)
    active = np.flatnonzero(observed[:n].any(axis=0))
    average = np.zeros_like(targets)
    held_out = np.zeros_like(targets)
    if not len(active):
        return average
    partitions = np.array_split(rng.permutation(active), min(folds, len(active)))
    for events in partitions:
        training = observed.copy()
        training[:n, events] = False
        fitted = _complete(loss, training)[:n]
        held_out[:, events] = fitted[:, events]
        average += fitted / len(partitions)
    return np.where(observed[:n], held_out, average)


def estimate_mean(loss, prediction):
    observed = np.isfinite(loss)
    n = observed.sum()
    if n == 0:
        return np.nan, np.nan, np.nan
    y = loss[observed]
    if n == 1:
        return y[0], np.nan, 0.
    N = len(prediction)
    weight = 0.
    if n < N and np.ptp(prediction) > 1e-12:
        weight = np.cov(y, prediction[observed])[0, 1] / prediction.var(ddof=1)
    adjustment = prediction.mean() - prediction[observed].mean()
    variance = y.var(ddof=1) / n - (1/n - 1/N) * weight**2 * prediction.var(ddof=1)
    return y.mean() + weight * adjustment, np.sqrt(max(0., variance)), weight


class CollabEvalBrier(RankingMethod):
    def __init__(self, *, folds=10, predictor='svd', confidence=0.9, pair=None, random_state=None):
        super().__init__(random_state=random_state)
        if type(folds) is not int or folds < 2:
            raise ValueError('folds must be an integer >= 2')
        if predictor not in ('svd', 'market'):
            raise ValueError('predictor must be svd or market')
        if not 0 < confidence < 1:
            raise ValueError('confidence must be between 0 and 1')
        if pair is not None and (not isinstance(pair, (tuple, list)) or len(pair) != 2
                                 or not all(isinstance(name, str) for name in pair) or pair[0] == pair[1]):
            raise ValueError('pair must contain two distinct forecaster IDs')
        self.pair = tuple(pair) if pair is not None else None
        self.folds = folds
        self.predictor = predictor
        self.confidence = confidence

    def fit(self, data):
        self._result = None
        loss = (data.forecasts - data.outcomes)**2
        anchors = []
        if data.market_forecasts is not None:
            anchors.append((data.market_forecasts - data.outcomes)**2)
        if self.predictor == 'market':
            if not anchors:
                raise ValueError('The market control requires market forecasts')
            prediction = np.broadcast_to(anchors[0], loss.shape)
        else:
            if data.anchor_forecasts is not None:
                anchors.extend((data.anchor_forecasts - data.outcomes)**2)
            if not anchors:
                raise ValueError('CollabEval requires at least one dense anchor')
            prediction = cross_predictions(loss, np.stack(anchors), self.folds,
                                           np.random.default_rng(self.random_state))
        pairwise_gap = None
        if self.pair:
            indices = [data.forecaster_ids.index(name) for name in self.pair]
            pairwise_gap = estimate_gap(self.pair, loss[indices], prediction[indices], self.confidence)
        means, errors, weights = np.array([estimate_mean(y, z) for y, z in zip(loss, prediction)]).T
        radius = NormalDist().inv_cdf((1 + self.confidence)/2) * errors
        self._result = RankingResult(data.forecaster_ids, -means, {
            'confidence': self.confidence, 'power_weights': weights,
            'mean_loss_intervals': np.column_stack([means - radius, means + radius])}, pairwise_gap=pairwise_gap)
        return self
