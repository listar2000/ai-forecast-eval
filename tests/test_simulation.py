import numpy as np
import pytest
from dataclasses import replace
from forecast_eval.simulation.config import SimulationConfig, ParticipationConfig, EventConfig, ForecasterConfig
from forecast_eval.simulation.generate import generate_world
from forecast_eval.experiments.config import config_from_dict
from forecast_eval.contracts import ObservedForecasts


def test_oracle_and_brier_identity():
    config = SimulationConfig()
    world = generate_world(config, 7)
    p, q = world.truth.probabilities, world.truth.potential_forecasts
    np.testing.assert_allclose(world.truth.risks, np.array(config.forecasters.epsilons) ** 2, atol=1e-15)
    exact = p * (q - 1) ** 2 + (1 - p) * q ** 2
    np.testing.assert_allclose(exact, p * (1-p) + (q-p) ** 2)
    assert q.min() >= 0 and q.max() <= 1


def test_mask_does_not_change_truth_or_other_streams():
    full = generate_world(SimulationConfig(), 10)
    sparse = generate_world(replace(SimulationConfig(), participation=ParticipationConfig('random', 0.2)), 10)
    np.testing.assert_array_equal(full.truth.potential_forecasts, sparse.truth.potential_forecasts)
    np.testing.assert_array_equal(full.truth.risks, sparse.truth.risks)
    a = full.observe(np.random.default_rng(3))
    b = sparse.observe(np.random.default_rng(3))
    np.testing.assert_array_equal(a.outcomes, b.outcomes)
    assert 0.15 < sparse.mask.mean() < 0.25
    assert not hasattr(b, 'probabilities')
    assert np.isnan(b.forecasts[~sparse.mask]).all()
    with pytest.raises(ValueError):
        b.forecasts[0, 0] = 0.5


def test_staggered_windows():
    cfg = replace(SimulationConfig(), participation=ParticipationConfig('staggered', active_fraction=0.4))
    world = generate_world(cfg, 4)
    assert (world.mask.sum(axis=1) == 400).all()
    assert world.mask[0, 0] and world.mask[-1, -1]
    assert not world.mask[0, -1]


@pytest.mark.parametrize('raw', [
    {'replicates': 0}, {'seed': -1}, {'mode': 'oops'}, {'unknown': 1},
    {'simulation': {'events': {'count': 0}}},
    {'simulation': {'events': {'probability_range': [0, 1]}}},
    {'simulation': {'forecasters': {'epsilons': [0, float('nan')]}}},
    {'simulation': {'participation': {'mechanism': 'oops'}}},
    {'methods': [{'name': 'missing'}]},
    {'methods': [{'name': 'mean_brier'}, {'name': 'mean_brier'}]},
    {'methods': [{'name': 'market_relative_brier'}]},
    {'metrics': ['not_a_metric']},
])
def test_invalid_configs(raw):
    with pytest.raises((ValueError, TypeError)):
        config_from_dict(raw)


def test_observation_validation():
    with pytest.raises(ValueError):
        ObservedForecasts(('a',), ('x',), [[1.1]], [1])
    with pytest.raises(ValueError):
        ObservedForecasts(('a',), ('x',), [[0.5]], [0.5])


def test_valid_boundary_and_invalid_overflow():
    valid = SimulationConfig(events=EventConfig(probability_range=(0.8,0.8)),
                             forecasters=ForecasterConfig(epsilons=(0,0.2)))
    data = generate_world(valid, 33).observe(np.random.default_rng(0))
    assert data.forecasts.max() == 1
    with pytest.raises(ValueError):
        SimulationConfig(events=EventConfig(probability_range=(0.8,0.8)),
                         forecasters=ForecasterConfig(epsilons=(0,0.200000000000005)))


def test_domain_shift_reverses_specialists_on_their_entry_windows():
    from pathlib import Path
    from forecast_eval.experiments.config import load_config

    config = load_config(Path(__file__).resolve().parents[1] / 'configs/domain_shift.yaml').simulation
    # Work the original three-person example by hand inside the larger scenario.
    config = replace(config, forecasters=replace(config.forecasters,
                     epsilons=(.02, .10, .18), second_domain_epsilons=(.18, .10, .02)))
    world = generate_world(config, 7)
    errors = (world.truth.potential_forecasts - world.truth.probabilities) ** 2
    np.testing.assert_allclose(world.truth.risks, [0.0164, 0.01, 0.0164])
    observed = np.nanmean(np.where(world.mask, errors, np.nan), axis=1)
    np.testing.assert_allclose(observed, [0.0344 / 6, 0.01, 0.0344 / 6])


@pytest.mark.parametrize('secondary', [(0.1,), (0.1, 0.4)])
def test_invalid_domain_errors(secondary):
    with pytest.raises(ValueError):
        SimulationConfig(forecasters=ForecasterConfig(
            generator='two_domain_error', epsilons=(0.1, 0.1), second_domain_epsilons=secondary))


def test_four_main_designs_share_world_and_only_change_reporting():
    from forecast_eval.experiments.config import load_config

    worlds = {}
    for name in ('complete', 'mcar', 'clustered', 'abstention'):
        config = load_config(f'configs/core/{name}.yaml').simulation
        worlds[name] = generate_world(config, 271)
    complete = worlds['complete']
    assert complete.mask.shape == (30, 1000) and complete.mask.all()
    assert complete.topics.sum() == 500 and np.any(np.diff(complete.topics[:500]))
    for world in worlds.values():
        np.testing.assert_array_equal(world.topics, complete.topics)
        np.testing.assert_array_equal(world.truth.potential_forecasts, complete.truth.potential_forecasts)
        np.testing.assert_array_equal(world.market_forecasts, complete.market_forecasts)
        np.testing.assert_array_equal(world.observe(np.random.default_rng(12)).outcomes,
                                      complete.observe(np.random.default_rng(12)).outcomes)
    # Topic expertise follows from the full-panel errors, independently of the mask.
    loss = (complete.truth.potential_forecasts - complete.truth.probabilities)**2
    stronger_topic = loss[:, complete.topics].mean(1) < loss[:, ~complete.topics].mean(1)
    assert stronger_topic.sum() == 15
    home = stronger_topic[:, None] == complete.topics
    assert .78 < worlds['clustered'].mask[home].mean() < .82
    assert .18 < worlds['clustered'].mask[~home].mean() < .22
    for block in (home, ~home):
        assert .48 < worlds['mcar'].mask[block].mean() < .52
    selective = worlds['abstention']
    rows = selective.selective_reporters
    assert rows.sum() == 15
    q = selective.truth.potential_forecasts
    np.testing.assert_array_equal(selective.mask[rows], np.maximum(q[rows], 1-q[rows]) >= .65)
    uncertain = np.maximum(q[~rows], 1-q[~rows]) < .65
    assert .47 < selective.mask[~rows][uncertain].mean() < .53
    assert not np.array_equal(rows, generate_world(config, 272).selective_reporters)


def test_reporting_context_validation_and_cutoff_boundary():
    from forecast_eval.simulation.participation import generate_mask

    with pytest.raises(ValueError, match='mixed_two_domain'):
        SimulationConfig(participation=ParticipationConfig('topic_block'))
    with pytest.raises(ValueError, match='threshold'):
        ParticipationConfig('confidence_threshold', confidence_threshold=.4)
    q = np.array([[.35, .3501, .5, .6499, .65]])
    mask = generate_mask(q.shape, ParticipationConfig('confidence_threshold'),
                         np.random.default_rng(8), forecasts=q, selective_reporters=np.array([True]))
    np.testing.assert_array_equal(mask, [[True, False, False, False, True]])
