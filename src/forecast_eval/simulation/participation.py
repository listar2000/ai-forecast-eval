import numpy as np
from .config import ParticipationConfig


def generate_mask(shape, config: ParticipationConfig, rng: np.random.Generator, *, forecasts=None,
                  topics=None, home_topics=None, selective_reporters=None):
    n, j = shape
    if config.mechanism == 'topic_block':
        if topics is None or home_topics is None:
            raise ValueError('topic_block requires event and forecaster topics')
        home = home_topics[:, None] == topics
        chances = np.where(home, config.home_probability, config.away_probability)
        return rng.random(shape) < chances
    if config.mechanism == 'confidence_threshold':
        if forecasts is None or selective_reporters is None:
            raise ValueError('confidence_threshold requires private forecasts and reporter policies')
        confident = np.maximum(forecasts, 1 - forecasts) >= config.confidence_threshold
        random_reports = rng.random(shape) < config.observation_probability
        return np.where(selective_reporters[:, None], confident, random_reports)
    if config.mechanism == 'complete':
        return np.ones(shape, dtype=bool)
    if config.mechanism == 'random':
        return rng.random(shape) < config.observation_probability
    if config.mechanism in ('paired_budget', 'independent_budget'):
        mask = np.zeros(shape, dtype=bool)
        if config.mechanism == 'paired_budget':
            mask[:, rng.choice(j, config.budget, replace=False)] = True
        else:
            for row in mask:
                row[rng.choice(j, config.budget, replace=False)] = True
        return mask
    # Ordered entrants have fixed-length contiguous lifetimes. Forecaster order
    # is epsilon order; reverse epsilons in config to reverse the skill/time trend.
    width = max(1, int(np.ceil(j * config.active_fraction)))
    starts = np.rint(np.linspace(0, j - width, n)).astype(int)
    events = np.arange(j)[None, :]
    return (events >= starts[:, None]) & (events < (starts + width)[:, None])
