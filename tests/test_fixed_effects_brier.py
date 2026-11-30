import numpy as np

from forecast_eval.contracts import ObservedForecasts
from forecast_eval.methods.registry import make_method


def fit(losses):
    losses = np.asarray(losses, float)
    n, m = losses.shape
    data = ObservedForecasts(tuple(map(str, range(n))), tuple(map(str, range(m))),
                             np.sqrt(losses), np.zeros(m))
    return make_method('fixed_effects_brier').fit(data).result()


def test_chain_recovers_indirect_gap_and_adjusted_level():
    # Forecaster effects 0, .1, .2; observed event effects .1, .4, .7.
    missing = np.nan
    result = fit([[.1, missing, missing, missing], [.2, .5, missing, missing],
                  [missing, .6, .9, missing], [missing] * 4])
    np.testing.assert_allclose(result.scores, [-.4, -.5, -.6, missing])


def test_unbalanced_noisy_fit_matches_full_dummy_regression():
    losses = np.array([[.1, .3, np.nan], [.2, .7, .1], [np.nan, .4, .5]])
    i, j = np.where(np.isfinite(losses))
    design = np.column_stack([np.eye(3)[i, 1:], np.eye(3)[j]])
    beta = np.linalg.lstsq(design, losses[i, j], rcond=None)[0]
    np.testing.assert_allclose(fit(losses).scores, -(np.r_[0, beta[:2]] + beta[2:].mean()))


def test_disconnected_and_empty_data_do_not_create_global_scores():
    for losses, components in [([[.1, np.nan], [np.nan, .2]], 2), ([[np.nan], [np.nan]], 0)]:
        result = fit(losses)
        assert result.diagnostics['observed_components'] == components
        assert np.isnan(result.scores).all()
