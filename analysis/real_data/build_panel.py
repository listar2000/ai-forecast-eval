"""ForecastBench parquet -> one tidy panel of resolved, single-question forecasts.
Drops: compound (multi-question) items, unresolved questions, resolved_to not exactly 0/1.
Keeps the imputed flag so 'missing' stays visible. Item = round x question x resolution date."""
import sys, glob, re
import numpy as np, pandas as pd
SRC, OUT = sys.argv[1], sys.argv[2]
MARKET = {'manifold', 'metaculus', 'polymarket', 'infer'}
BOTS = {'Always 0', 'Always 0.5', 'Always 1', 'Random Uniform', 'Imputed Forecaster', 'Naive Forecaster', 'LLM Crowd',
        'Superforecaster median forecast', 'Public median forecast'}


def canon(name):
    """ForecastBench renamed its runs in July 2026: 'GPT-5-Mini (zero shot with freeze values)' became
    'gpt-5-mini-zero-shot-with-freeze-values' (Claude runs also gained a '-1024' token budget)."""
    s = re.sub(r'[^a-z0-9.]+', '-', name.lower()).strip('-')
    return s.replace('-1024-', '-')


parts = []
for p in sorted(glob.glob(SRC + '/*.parquet')):
    d = pd.read_parquet(p)
    d = d[d.direction.astype(str).str.len() == 0]
    d = d[d.resolved.astype(bool) & d.resolved_to.isin([0, 1]) & d.forecast.notna()]
    for c in ('id', 'source', 'resolution_date', 'round', 'org', 'model', 'model_org', 'file'):
        d[c] = d[c].astype(str)
    d['market'] = d.source.isin(MARKET)
    d['h'] = (pd.to_datetime(d.resolution_date) - pd.to_datetime(d['round'])).dt.days
    # market questions have one row; key them without their resolution date
    d['item'] = d['round'] + '|' + d.source + '|' + d.id + '|' + np.where(d.market, 'm', d.h.astype(str))
    d['fc'] = d.org + ' / ' + d.model.map({m: canon(m) for m in d.model.unique()})
    parts.append(d.drop(columns=['direction', 'resolved']))
a = pd.concat(parts, ignore_index=True)
a['bot'] = a.model.isin(BOTS)
a['loss'] = (a.forecast - a.resolved_to) ** 2
dup = a.duplicated(['fc', 'item']).sum()
print('rows', len(a), 'dups', dup)
a = a.drop_duplicates(['fc', 'item'])
for c in ('id', 'source', 'resolution_date', 'round', 'org', 'model', 'model_org', 'file', 'item', 'fc'):
    a[c] = a[c].astype('category')
a.to_parquet(OUT)
print(a[a.bot].model.value_counts()[lambda s: s > 0]); print(a.nunique())
