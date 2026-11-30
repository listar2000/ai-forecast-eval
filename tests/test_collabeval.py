import numpy as np

from forecast_eval.methods.collabeval import cross_predictions, estimate_mean
from forecast_eval.methods.registry import make_method
from forecast_eval.contracts import ObservedForecasts


def test_fold_hides_all_targets_on_same_event():
    data = np.arange(30, dtype=float).reshape(3, 10)/30
    anchor = np.linspace(.01, .2, 10)[None, :]
    def predict(x):
        return cross_predictions(x, anchor, 5, np.random.default_rng(42))
    original = predict(data)
    data[:, 2] += .2
    np.testing.assert_allclose(predict(data)[:, 2], original[:, 2])


def test_complete_overlap_returns_exact_mean_and_classical_se():
    y = np.array([.2, .5, .3])
    mean, se, _ = estimate_mean(y, np.array([.1, .8, .01]))
    np.testing.assert_allclose([mean, se], [y.mean(), y.std(ddof=1)/np.sqrt(3)])


def test_constant_control_empty_history_and_singleton():
    loss = np.array([.1, np.nan, .3])
    np.testing.assert_allclose(estimate_mean(loss, np.ones(3)), [.2, .1, 0])
    data = ObservedForecasts(('empty', 'single'), ('a', 'b'), [[np.nan]*2, [.2, np.nan]],
                             [0, 1], [.25, .5])
    result = make_method('collabeval_brier', random_state=9).fit(data).result()
    np.testing.assert_allclose(result.scores, [np.nan, -.04])
    assert np.isnan(result.diagnostics['mean_loss_intervals']).all()


def test_complete_pair_is_paired_mean_and_standard_error():
    from statistics import NormalDist
    from forecast_eval.methods.collabeval_pair import estimate_gap

    y = np.array([[.1, .25, .35, .6], [.5, .45, .3, .1]])
    z = np.flip(y, axis=1)
    gap = estimate_gap(('first', 'second'), y, z, .9)
    differences = y[0] - y[1]
    radius = NormalDist().inv_cdf(.95) * differences.std(ddof=1)/2
    np.testing.assert_allclose([gap.estimate, gap.upper-gap.estimate], [differences.mean(), radius])


def test_paired_control_uses_full_panel_variance_with_singular_q():
    from forecast_eval.methods.collabeval_pair import estimate_gap

    x = np.arange(6, dtype=float)/10
    predictions = np.stack((x, x))
    losses = np.stack((x+.1, 2*x))
    losses[:, 3:] = np.nan
    gap = estimate_gap(('a', 'b'), losses, predictions, .9)
    # For identical controls the pseudoinverse reduces to a single control
    # for the observed loss difference. Its fitted slope is -.01/.035.
    observed_difference = (losses[0, :3] - losses[1, :3]).mean()
    expected = observed_difference - (.01/.035) * (x.mean() - x[:3].mean())
    np.testing.assert_allclose(gap.estimate, expected, atol=1e-12)
    assert gap.overlap == 3


def test_independent_nonoverlapping_gap_reverses_with_pair_order():
    from forecast_eval.methods.collabeval_pair import estimate_gap

    z = np.array([[.1, .2, .6, .1, .9, .2], [.7, .3, .8, .4, .2, .6]])
    y = z.copy()
    y[0, :3] = y[1, 3:] = np.nan
    ab = estimate_gap(('a', 'b'), y, z, .9)
    ba = estimate_gap(('b', 'a'), y[::-1], z[::-1], .9)
    np.testing.assert_allclose([ab.estimate, ab.lower], [-ba.estimate, -ba.upper])
    assert ab.overlap == 0


def test_fixed_budgets_and_anchor_rng_are_independent():
    from dataclasses import replace
    from forecast_eval.simulation.config import ParticipationConfig, SimulationConfig
    from forecast_eval.simulation.generate import generate_world

    base = SimulationConfig(anchor_epsilons=(.02, .08))
    for mechanism in ('independent_budget', 'paired_budget'):
        config = replace(base, participation=ParticipationConfig(mechanism, budget=100))
        world = generate_world(config, 555)
        no_anchors = generate_world(replace(config, anchor_epsilons=()), 555)
        np.testing.assert_array_equal(world.mask, no_anchors.mask)
        np.testing.assert_array_equal(world.truth.potential_forecasts, no_anchors.truth.potential_forecasts)
        assert (world.mask.sum(axis=1) == 100).all()
        assert np.array_equal(world.mask[0], world.mask[1]) == (mechanism == 'paired_budget')
        assert world.anchor_forecasts.shape == (2, 1000)
        sample = world.observe(np.random.default_rng(0))
        result = make_method('collabeval_brier', {'pair': sample.forecaster_ids[:2]}, 0).fit(sample).result()
        assert len(result.scores) == len(world.truth.risks)
        assert np.isfinite(result.pairwise_gap.estimate)


def test_runner_serializes_gap_and_leaves_scores_in_input_order():
    from forecast_eval.experiments.config import config_from_dict
    from forecast_eval.experiments.runner import run_experiment

    ids = ['forecaster_002', 'forecaster_000']
    cfg = config_from_dict({'replicates': 1, 'simulation': {
        'events': {'count': 20}, 'anchor_epsilons': [.1],
        'participation': {'mechanism': 'paired_budget', 'budget': 10}},
        'methods': [{'name': 'collabeval_brier', 'parameters': {'pair': ids}}]})
    rows, _ = run_experiment(cfg)
    gap = rows[0]['pairwise_gap']
    assert [gap['left'], gap['right']] == ids
    assert gap['overlap'] == 10 and gap['lower'] <= gap['estimate'] <= gap['upper']
    assert rows[0]['status'] == 'ok' and len(rows[0]['scores']) == len(cfg.simulation.forecasters.epsilons)
