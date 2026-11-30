"""Summarize population mean Brier inference for resampled uniform-event worlds."""
import json
from pathlib import Path
import sys

import numpy as np


def report(path):
    config = json.loads((path / 'config.json').read_text())
    if config['mode'] != 'resample_world' or config['simulation']['events']['generator'] != 'uniform':
        raise ValueError('Requires resampled uniform-event worlds')
    lo, hi = config['simulation']['events']['probability_range']
    noise = (lo + hi)/2 - (lo*lo + lo*hi + hi*hi)/3
    rows = {}
    for line in (path / 'replicates.jsonl').read_text().splitlines():
        r = json.loads(line)
        if r['method_name'] not in ('mean_brier', 'collabeval_brier') or r['scores'] is None:
            continue
        target = noise + np.array(r['oracle_risks'])
        means = -np.array(r['scores'], float)
        intervals = r['diagnostics'].get('mean_loss_intervals')
        for i, error in enumerate(means - target):
            if np.isfinite(error):
                values = rows.setdefault(r['method'], [[], [], []])
                values[0].append(error**2)
                if intervals and None not in intervals[i]:
                    lower, upper = intervals[i]
                    values[1].append(lower <= target[i] <= upper)
                    values[2].append(upper - lower)
    for name, (errors, covered, widths) in rows.items():
        print(f'{name}: MSE={np.mean(errors):.7f} (n={len(errors)})', end='')
        if covered:
            print(f', coverage={np.mean(covered):.3f}, width={np.mean(widths):.5f} (n={len(widths)})', end='')
        print()


if __name__ == '__main__':
    report(Path(sys.argv[1]))
