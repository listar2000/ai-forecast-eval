"""ForecastBench July 2024 human survey: individual superforecasters and general public -> tidy tables."""
import sys, json
import numpy as np, pandas as pd
SUP, PUB, RES, OUT = sys.argv[1:5]
res = pd.DataFrame(json.load(open(RES))['resolutions'])
res = res[res.direction.isna()]
res['id'] = res['id'].astype(str)
MARKET = {'manifold', 'metaculus', 'polymarket', 'infer'}
out = []
for grp, p in (('super', SUP), ('public', PUB)):
    f = pd.DataFrame(json.load(open(p))['forecasts'])
    f = f[f.direction.isna()].copy()
    f['id'] = f['id'].astype(str); f['grp'] = grp
    f['market'] = f.source.isin(MARKET)
    f['forecast'] = pd.to_numeric(f.forecast, errors='coerce')
    for c in ('reasoning', 'searches', 'consulted_urls'):  # absent from the public file
        if c not in f: f[c] = None
    out.append(f[['grp', 'user_id', 'source', 'id', 'market', 'resolution_date', 'forecast', 'reasoning', 'searches', 'consulted_urls']])
h = pd.concat(out, ignore_index=True)
rm = res[res.source.isin(MARKET)].drop_duplicates(['source', 'id'])[['source', 'id', 'resolved_to', 'resolved']]
rd = res[~res.source.isin(MARKET)][['source', 'id', 'resolution_date', 'resolved_to', 'resolved']]
a = h[h.market].merge(rm, on=['source', 'id'], how='left')
b = h[~h.market].merge(rd, on=['source', 'id', 'resolution_date'], how='left')
h = pd.concat([a, b], ignore_index=True)
h['why_len'] = h.reasoning.fillna('').str.len()
h['n_search'] = h.searches.map(lambda x: len(x) if isinstance(x, list) else 0)
h = h.drop(columns=['reasoning', 'searches', 'consulted_urls'])
h.to_parquet(OUT)
