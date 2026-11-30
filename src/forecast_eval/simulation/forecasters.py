import numpy as np
from .config import ForecasterConfig, MarketConfig


def generate_forecasts(probabilities, config: ForecasterConfig, rng: np.random.Generator):
    signs = rng.choice([-1.0, 1.0], size=(len(config.epsilons), len(probabilities)))
    magnitudes = np.asarray(config.epsilons)[:, None]
    if config.generator == 'two_domain_error':
        second_domain = np.arange(len(probabilities)) >= len(probabilities) // 2
        magnitudes = np.where(second_domain, np.asarray(config.second_domain_epsilons)[:, None], magnitudes)
    return probabilities[None, :] + magnitudes * signs


def generate_market(probabilities, config: MarketConfig, rng: np.random.Generator):
    if not config.enabled:
        return None
    return probabilities + config.epsilon * rng.choice([-1.0, 1.0], size=len(probabilities))
