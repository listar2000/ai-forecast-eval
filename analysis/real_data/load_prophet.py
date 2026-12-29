"""Prophet Arena subset -> tidy event table and contract table."""
import sys, json, ast, re
import numpy as np, pandas as pd
src, out = sys.argv[1], sys.argv[2]

def parse(s):
    try: return json.loads(s)
    except Exception: return ast.literal_eval(s)

d = pd.read_csv(src)
for c in ('snapshot_time', 'close_time'):
    d[c] = pd.to_datetime(d[c], utc=True, format='ISO8601')
ev, ct = [], []
for r in d.itertuples():
    book, y, names = parse(r.market_data), parse(r.market_outcome), parse(r.markets)
    src_ = parse(r.sources)
    for k, n in enumerate(names):
        b = book.get(n) or {}
        ct.append(dict(submission_id=r.submission_id, event_ticker=r.event_ticker, k=k, name=n, y=y.get(n),
                       yes_ask=b.get('yes_ask'), yes_bid=b.get('yes_bid'), no_ask=b.get('no_ask'),
                       no_bid=b.get('no_bid'), liquidity=b.get('liquidity')))
    ev.append(dict(submission_id=r.submission_id, event_ticker=r.event_ticker, title=r.title, category=r.category,
                   snapshot=r.snapshot_time, close=r.close_time, n=len(names), n_yes=sum(v == 1 for v in y.values()),
                   n_sources=len(src_), series=r.event_ticker.split('-')[0], rules=r.rules))
ev, ct = pd.DataFrame(ev), pd.DataFrame(ct)
ev['horizon_d'] = (ev.close - ev.snapshot).dt.total_seconds() / 86400
for c in ('yes_ask', 'yes_bid', 'no_ask', 'no_bid', 'liquidity', 'y'):
    ct[c] = pd.to_numeric(ct[c], errors='coerce')
ct['mid'] = (ct.yes_ask + ct.yes_bid) / 200
ct['ask'] = ct.yes_ask / 100
ct['spread'] = (ct.yes_ask - ct.yes_bid) / 100
ev.to_parquet(out + '_events.parquet'); ct.to_parquet(out + '_contracts.parquet')
print(len(ev), len(ct))
