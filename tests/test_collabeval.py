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
