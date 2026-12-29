"""Flatten ForecastBench's processed forecast sets (one JSON per model x round) to parquet."""
import json, glob, os, sys
from multiprocessing import Pool
import pandas as pd

SRC, OUT = sys.argv[1], sys.argv[2]

def one(path):
    d = json.load(open(path))
    f = pd.DataFrame(d['forecasts'])
    if f.empty:
        return None
    f = f[['id', 'source', 'direction', 'resolution_date', 'resolved_to', 'resolved',
           'forecast', 'imputed', 'market_value_on_due_date']].copy()
    f['id'] = f['id'].map(lambda x: '|'.join(map(str, x)) if isinstance(x, (list, tuple)) else str(x))
    f['direction'] = f['direction'].map(lambda x: ','.join(map(str, x)) if isinstance(x, (list, tuple)) else str(x or ''))
    f['resolution_date'] = f['resolution_date'].astype(str).str[:10]
    for c in ('resolved_to', 'forecast', 'market_value_on_due_date'):
        f[c] = pd.to_numeric(f[c], errors='coerce').astype('float32')
    f['round'] = d['forecast_due_date'][:10]
    f['org'] = d['organization']; f['model'] = d['model']; f['model_org'] = d.get('model_organization')
    f['eligible'] = bool(d.get('leaderboard_eligible', True))
    f['file'] = os.path.basename(path)
    return f

if __name__ == '__main__':
    files = sorted(glob.glob(SRC + '/*/*.json'))
    rounds = sorted({p.split('/')[-2] for p in files})
    os.makedirs(OUT, exist_ok=True)
    with Pool(min(8, os.cpu_count())) as pool:
        for r in rounds:
            parts = [x for x in pool.imap(one, [p for p in files if p.split('/')[-2] == r], 4) if x is not None]
            df = pd.concat(parts, ignore_index=True)
            for c in ('source', 'direction', 'round', 'org', 'model', 'model_org', 'file', 'id', 'resolution_date'):
                df[c] = df[c].astype('category')
            df.to_parquet(f'{OUT}/{r}.parquet')
            print(r, len(parts), len(df), flush=True)
