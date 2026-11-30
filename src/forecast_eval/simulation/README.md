# Simulation

How often would a leaderboard recover the best forecaster if every model could answer the same questions? We generate that complete world first, then hide forecasts according to the participation design.

## From a world to an observed panel

1. Draw each event probability $p_j$ independently from the configured uniform interval. Forecaster $i$ issues a potential forecast $q_{ij}=p_j+s_{ij}\epsilon_{i,d(j)}$, with independent, equally likely signs $s_{ij}\in\{-1,1\}$. The basic generator uses one error magnitude per forecaster. The two-domain generator switches magnitudes after the first $\lfloor J/2\rfloor$ events. Bounds are checked before sampling.
2. Draw one $Y_j\sim\mathrm{Bernoulli}(p_j)$ per event and share it across forecasters. A mask $M_{ij}$ selects the reports each method sees. An enabled market reports on every event with its own error magnitude and independent signs.
3. Evaluate against $R_i=J^{-1}\sum_j(q_{ij}-p_j)^2$, using every potential forecast. Since expected Brier loss is $p_j(1-p_j)+(q_{ij}-p_j)^2$, the common-panel ordering by expected loss is exactly the ordering by $R_i$. Methods see the masked forecasts, outcomes and optional market. Only the evaluator gets the oracle.

## Runnable designs

| Scenario | What varies | What the comparison isolates |
| --- | --- | --- |
| [Complete overlap](../../../configs/complete_overlap.yaml) | Everyone answers the same 1,000 questions. | Outcome noise with a common question mix. |
| [Random missingness](../../../configs/random_missingness.yaml) | Each model–question pair is observed independently with probability 0.35. | Loss of observations without systematic selection. |
| [Staggered participation](../../../configs/staggered_participation.yaml) | Five forecasters enter in order, each active for 600 of 1,000 events. | Changes in the peer group under constant individual error magnitudes. |
| [Domain shift](../../../configs/domain_shift.yaml) | Two specialists and one generalist have staggered windows across two consecutive topics. | A specialist sees 500 strong-domain and 100 weak-domain questions. Its window risk is 0.00573, versus 0.0164 overall. The generalist has risk 0.01 on both. |
| [Fixed world](../../../configs/fixed_world.yaml) | Resample outcomes on the same complete panel. | Conditional variability given the probabilities, potential forecasts, and mask. |

The first four examples redraw the whole world per replicate. Domain shift changes forecaster accuracy by topic while keeping the probability distribution fixed. Every method receives the same observations within a replicate.

## Implementation

[generate.py](generate.py) assembles a world from independent random streams. Calling `world.observe(rng)` samples one outcome per event and exposes each forecaster’s selected predictions.

| File | Responsibility |
| --- | --- |
| [config.py](config.py) | Validate generator names, parameters, and probability bounds |
| [events.py](events.py) and [forecasters.py](forecasters.py) | Draw event probabilities, potential forecasts, and the optional market forecast |
| [participation.py](participation.py) | Select the forecaster–event pairs that will be observed |
| [outcomes.py](outcomes.py) and [truth.py](truth.py) | Sample binary outcomes and compute oracle risks on the common event set |

**Add a setting.** To vary coverage, copy the [random missingness config](../../../configs/random_missingness.yaml) and change `simulation.participation.observation_probability`. For a new participation mechanism, accept its name and parameters in `ParticipationConfig`, then implement its branch in `generate_mask`. Return a boolean mask shaped like the full forecast matrix and use the supplied RNG. Check the expected coverage and confirm that changing only participation preserves oracle risks. See the [simulation tests](../../../tests/test_simulation.py).

The [prospective budget experiment](../../../configs/collabeval_prospective.yaml) assigns an exact uniform random budget to each target, either independently or using a common subset. Optional `anchor_epsilons` generate auxiliary forecasters with complete event coverage on a separate random stream. Only target rows are ranked.
