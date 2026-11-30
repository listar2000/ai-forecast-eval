from dataclasses import dataclass
import numpy as np
from ..contracts import ObservedForecasts, SimulationTruth, readonly_array
from .config import SimulationConfig
from .events import generate_events
from .forecasters import generate_forecasts, generate_market
from .participation import generate_mask
from .outcomes import sample_outcomes
from .truth import compute_truth


@dataclass(frozen=True)
class SimulationWorld:
    truth: SimulationTruth
    mask: np.ndarray
    market_forecasts: object
    anchor_forecasts: object = None
    topics: object = None
    selective_reporters: object = None

    def observe(self, rng):
        truth = self.truth
        return ObservedForecasts(
            truth.forecaster_ids,
            tuple(f'event_{j:05d}' for j in range(len(truth.probabilities))),
            np.where(self.mask, truth.potential_forecasts, np.nan),
            sample_outcomes(truth.probabilities, rng), self.market_forecasts, self.anchor_forecasts)


def generate_world(config: SimulationConfig, seed):
    streams = [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(7)]
    p = generate_events(config.events, streams[0])
    topics = None
    home_topics = None
    if config.forecasters.generator == 'mixed_two_domain_error':
        topics = readonly_array(streams[5].permutation(len(p)) >= len(p)//2, bool)
        home_topics = np.asarray(config.forecasters.second_domain_epsilons) < config.forecasters.epsilons
    q = generate_forecasts(p, config.forecasters, streams[1], topics=topics)
    selective_reporters = None
    if config.participation.mechanism == 'confidence_threshold':
        count = round(len(q) * config.participation.selective_fraction)
        selective_reporters = readonly_array(streams[6].permutation(len(q)) < count, bool)
    mask = generate_mask(q.shape, config.participation, streams[2], forecasts=q,
                         topics=topics, home_topics=home_topics, selective_reporters=selective_reporters)
    market = generate_market(p, config.market, streams[3])
    anchors = None
    if config.anchor_epsilons:
        signs = streams[4].choice([-1., 1.], size=(len(config.anchor_epsilons), len(p)))
        anchors = readonly_array(p + np.asarray(config.anchor_epsilons)[:, None] * signs)
    ids = tuple(f'forecaster_{i:03d}' for i in range(len(q)))
    truth = compute_truth(ids, p, q)
    return SimulationWorld(truth, readonly_array(mask, bool), None if market is None else readonly_array(market), anchors, topics, selective_reporters)
