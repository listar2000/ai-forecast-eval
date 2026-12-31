import numpy as np
import pytest

from forecast_eval.contracts import ObservedForecasts
from forecast_eval.methods.registry import make_method


def fit(q, y, m, mode):
    data = ObservedForecasts(('A', 'B'), tuple(map(str, range(len(y)))), q, y, m)
    return make_method('weighted_fixed_effects_brier', {'weighting': mode}).fit(data).result()


@pytest.mark.parametrize('mode', ['market_event', 'forecaster_market'])
def test_realized_outcome_does_not_set_event_weights(mode):
    # Inverse realized market loss gives each No 16 times the weight of Yes.
    result = fit([[.2] * 5, [.1] * 5], [0] * 4 + [1], [.2] * 5, mode)
    np.testing.assert_allclose(result.scores, [-.16, -.17])


@pytest.mark.parametrize('mode', ['market_event', 'forecaster_market'])
def test_market_difficulty_cannot_reweight_complete_topics(mode):
    # A wins topic one; B wins the equally weighted panel.
    market = np.repeat([.2, .5], 20)
    y = [0] * 16 + [1] * 4 + [0] * 10 + [1] * 10
    signs = np.tile([-1, 1], 20)
    q = [market + signs * np.repeat(errors, 20) for errors in ((.04, .18), (.14, .08))]
    np.testing.assert_allclose(fit(q, y, market, mode).scores, [-.222, -.218])


def test_market_weights_fit_missing_cells_only():
    # Shared gaps are .03 and -.16 with ex ante weights 1/.16 and 1/.25.
    # B's missing loss is A's observed loss less the fitted A-B gap.
    gap = (.03 / .16 - .16 / .25) / (1 / .16 + 1 / .25)
    result = fit([[.2, .3, .5], [.1, .5, np.nan]], [0, 0, 0], [.2, .5, .4], 'market_event')
    np.testing.assert_allclose(result.scores, [-.38 / 3, -(.01 + .25 + .25 - gap) / 3])


def test_no_market_bridge_across_disjoint_panels():
    result = fit([[.2, np.nan], [np.nan, .5]], [0, 1], [.2, .5], 'market_event')
    assert np.isnan(result.scores).all()
