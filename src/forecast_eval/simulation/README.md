# Simulation

How often would a leaderboard recover the best forecaster if every model could answer the same questions? We generate that complete world first, then hide forecasts according to the participation design.

## From a world to an observed panel

1. Draw each event probability $p_j$ independently from the configured uniform interval. Forecaster $i$ issues a potential forecast $q_{ij}=p_j+s_{ij}\epsilon_{i,d(j)}$, with independent, equally likely signs $s_{ij}\in\{-1,1\}$. The basic generator uses one error magnitude per forecaster. The two-domain generator switches magnitudes after the first $\lfloor J/2\rfloor$ events. Bounds are checked before sampling.
2. Draw one $Y_j\sim\mathrm{Bernoulli}(p_j)$ per event and share it across forecasters. A mask $M_{ij}$ selects the reports each method sees. An enabled market reports on every event with its own error magnitude and independent signs.
3. Evaluate against $R_i=J^{-1}\sum_j(q_{ij}-p_j)^2$, using every potential forecast. Since expected Brier loss is $p_j(1-p_j)+(q_{ij}-p_j)^2$, the common-panel ordering by expected loss is exactly the ordering by $R_i$. Methods see the masked forecasts, outcomes and optional market. Only the evaluator gets the oracle.

## The four main designs

Each simulated benchmark has **30 ranked forecasters and 1,000 binary events**. Fifteen specialize in each of two topics. There are 500 questions per topic, shuffled into the same sequence for all four settings. Every forecaster is more accurate on their own topic, and some lose more accuracy than others outside it. The same market forecast is available on every event. Within a replicate, the only change across settings is which forecasts become visible.

| Setting | Who forecasts on each event? |
| --- | --- |
| [Everyone answers](../../../configs/core/complete.yaml) | All 30 forecasters report on all 1,000 events. This measures ranking error from finite outcomes alone, given the forecasts. |
| [Completely missing at random](../../../configs/core/mcar.yaml) | Flip an independent fair coin for each forecaster–event pair. |
| [Clustered by topic](../../../configs/core/clustered.yaml) | A specialist answers 80% of questions in their stronger topic and 20% in the other, in expectation. The cross-topic reports connect the groups. |
| [Confidence-based abstention](../../../configs/core/abstention.yaml) | Randomly choose 15 forecasters to withhold private forecasts strictly between 35% and 65%. The other 15 answer by fair coin. Everyone forms their forecast before the outcome is known. |

Home topic is defined by the smaller of the two configured error magnitudes. The shuffled topic labels and the randomly assigned reporting policies have dedicated random streams and stay inside the simulator. A single market forecast serves as a reference and is excluded from the 30 ranked rows. See the [results tables](../../../README.md#ranking-results) and the [design rationale](../../../reading/participation-design.md).

## Implementation

[generate.py](generate.py) assembles a world from independent random streams. Calling `world.observe(rng)` samples one outcome per event and exposes each forecaster’s selected predictions.

| File | Responsibility |
| --- | --- |
| [config.py](config.py) | Validate generator names, parameters, and probability bounds |
| [events.py](events.py) and [forecasters.py](forecasters.py) | Draw event probabilities, potential forecasts, and the optional market forecast |
| [participation.py](participation.py) | Select the forecaster–event pairs that will be observed |
| [outcomes.py](outcomes.py) and [truth.py](truth.py) | Sample binary outcomes and compute oracle risks on the common event set |

**Add a setting.** To vary coverage, copy the [MCAR config](../../../configs/core/mcar.yaml) and change `simulation.participation.observation_probability`. For a new participation mechanism, accept its name and parameters in `ParticipationConfig`, then implement its branch in `generate_mask`. Return a boolean mask shaped like the full forecast matrix and use the supplied RNG. Check the expected coverage and confirm that changing only participation preserves oracle risks. See the [simulation tests](../../../tests/test_simulation.py).
