"""Print the two main results tables from the four saved CLI summaries."""
import json
import sys
from pathlib import Path

import numpy as np
from forecast_eval.experiments.config import config_from_dict
from forecast_eval.simulation.generate import generate_world

DESIGNS = {'complete': 'Everyone answers', 'mcar': 'Completely random',
           'clustered': 'Clustered by topic', 'abstention': 'Confidence-based abstention'}
METHODS = {'mean_brier': 'Mean Brier', 'peer_brier': 'Peer Brier',
           'market_relative_brier': 'Market-relative', 'fixed_effects_brier': 'Fixed effects',
           'tuned_market': 'Tuned market', 'collabeval_brier': 'CollabEval'}


def tables(directory):
    summaries = {name: json.loads((directory / name / 'summary.json').read_text())['methods']
                 for name in DESIGNS}
    for metric, title in [('pairwise_accuracy', 'Forecaster pairs correctly ordered (%)'),
                          ('best_selection', 'Runs selecting the best forecaster (%)')]:
        print(f'**{title}**\n')
        print('| Setting | ' + ' | '.join(METHODS.values()) + ' |')
        print('| --- | ' + ' | '.join(['---:'] * len(METHODS)) + ' |')
        for name, label in DESIGNS.items():
            cells = []
            for method in METHODS:
                run = summaries[name][method]
                result = run['metrics'][metric]
                if result['n_valid'] != run['replicates'] or not result['n_valid']:
                    raise ValueError(f'Incomplete {name}/{method}/{metric} results')
                cells.append(f"{100 * result['mean']:.2f}")
            print('| ' + label + ' | ' + ' | '.join(cells) + ' |')
        print()


def report_abstention_winners(directory):
    config = config_from_dict(json.loads((directory / 'config.json').read_text()))
    selected = true_best = 0.0
    runs = 0
    with (directory / 'replicates.jsonl').open() as records:
        for line in records:
            record = json.loads(line)
            if record['method'] != 'mean_brier':
                continue
            world = generate_world(config.simulation, record['world_seed'])
            scores = np.asarray(record['scores'])
            risks = world.truth.risks
            # Each tied winner receives an equal share, as in best-model selection.
            selected += world.selective_reporters[scores >= scores.max() - 1e-12].mean()
            true_best += world.selective_reporters[risks <= risks.min() + 1e-12].mean()
            runs += 1
    print(f'Mean Brier selected a confidence-based reporter in {selected:g}/{runs} runs. '
          f'The true best was in that group in {true_best:g}/{runs} runs.')


if __name__ == '__main__':
    directory = Path(sys.argv[1])
    tables(directory)
    report_abstention_winners(directory / 'abstention')
