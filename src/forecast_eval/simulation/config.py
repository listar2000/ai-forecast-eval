"""Validated, explicit components for the initial simulation family."""
from dataclasses import dataclass, field
from typing import Tuple
import math


def probability(x, name):
    if not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) or not 0 <= x <= 1:
        raise ValueError(f'{name} must be a finite probability')


@dataclass(frozen=True)
class EventConfig:
    generator: str = 'uniform'
    count: int = 1000
    probability_range: Tuple[float, float] = (0.2, 0.8)

    def __post_init__(self):
        if self.generator != 'uniform':
            raise ValueError('Unknown event generator')
        if type(self.count) is not int or self.count < 1:
            raise ValueError('Event count must be a positive integer')
        if len(self.probability_range) != 2:
            raise ValueError('probability_range must have two endpoints')
        lo, hi = self.probability_range
        probability(lo, 'lower endpoint'); probability(hi, 'upper endpoint')
        if lo > hi:
            raise ValueError('Invalid probability range')


@dataclass(frozen=True)
class ForecasterConfig:
    generator: str = 'additive_error'
    epsilons: Tuple[float, ...] = (0.0, 0.025, 0.05, 0.1, 0.15)
    sign_policy: str = 'independent_symmetric'
    second_domain_epsilons: Tuple[float, ...] = ()

    def __post_init__(self):
        if self.generator not in ('additive_error', 'two_domain_error') or self.sign_policy != 'independent_symmetric':
            raise ValueError('Unknown forecaster generator or sign policy')
        if len(self.epsilons) < 2:
            raise ValueError('At least two forecasters are required')
        if self.generator == 'two_domain_error':
            if len(self.second_domain_epsilons) != len(self.epsilons):
                raise ValueError('Supply one second-domain epsilon per forecaster')
        elif self.second_domain_epsilons:
            raise ValueError('second_domain_epsilons requires two_domain_error')
        for epsilon in (*self.epsilons, *self.second_domain_epsilons):
            probability(epsilon, 'epsilon')


@dataclass(frozen=True)
class ParticipationConfig:
    mechanism: str = 'complete'
    observation_probability: float = 0.5
    active_fraction: float = 0.6
    budget: int = 0

    def __post_init__(self):
        if self.mechanism not in ('complete', 'random', 'staggered', 'independent_budget', 'paired_budget'):
            raise ValueError('Unknown participation mechanism')
        probability(self.observation_probability, 'observation_probability')
        if type(self.budget) is not int or self.budget < 0:
            raise ValueError('budget must be a nonnegative integer')
        if self.mechanism.endswith('_budget') != (self.budget > 0):
            raise ValueError('A positive budget is required only for fixed-budget assignment')
        probability(self.active_fraction, 'active_fraction')
        if self.active_fraction == 0:
            raise ValueError('active_fraction must be positive')


@dataclass(frozen=True)
class MarketConfig:
    enabled: bool = False
    epsilon: float = 0.1

    def __post_init__(self):
        if type(self.enabled) is not bool:
            raise ValueError('market.enabled must be boolean')
        probability(self.epsilon, 'market epsilon')


@dataclass(frozen=True)
class TruthConfig:
    target: str = 'mean_squared_probability_error'
    reference_weights: str = 'uniform'

    def __post_init__(self):
        if self.target != 'mean_squared_probability_error' or self.reference_weights != 'uniform':
            raise ValueError('Only uniform common-reference probability-error risk is implemented')


@dataclass(frozen=True)
class SimulationConfig:
    events: EventConfig = field(default_factory=EventConfig)
    forecasters: ForecasterConfig = field(default_factory=ForecasterConfig)
    participation: ParticipationConfig = field(default_factory=ParticipationConfig)
    market: MarketConfig = field(default_factory=MarketConfig)
    truth: TruthConfig = field(default_factory=TruthConfig)
    anchor_epsilons: Tuple[float, ...] = ()

    def __post_init__(self):
        lo, hi = self.events.probability_range
        if self.forecasters.generator == 'two_domain_error' and self.events.count < 2:
            raise ValueError('Both domains require at least one event')
        errors = [*self.forecasters.epsilons, *self.forecasters.second_domain_epsilons]
        if self.participation.budget > self.events.count:
            raise ValueError('Assignment budget exceeds available events')
        for epsilon in self.anchor_epsilons:
            probability(epsilon, 'anchor epsilon')
            errors.append(epsilon)
        if self.market.enabled:
            errors.append(self.market.epsilon)
        if max(errors) > lo or max(errors) + hi > 1:
            raise ValueError('Additive errors would leave [0, 1]; narrow errors or probability range (no clipping)')
