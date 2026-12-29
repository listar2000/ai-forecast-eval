"""How the real forecaster x event matrix is filled, next to the repository's four settings.
Usage: python -I matrix_fill.py D/panel.parquet out.json"""
import sys, json
import numpy as np, pandas as pd
d = pd.read_parquet(sys.argv[1], columns=['fc', 'item', 'round', 'source', 'bot', 'imputed'])
d = d[~d.bot]
items = d.drop_duplicates('item')[['item', 'round', 'source']]
d = d[~d.imputed]
fc, fi = np.unique(d.fc.astype(str), return_inverse=True)
rounds = np.sort(items['round'].astype(str).unique()); R = len(rounds)
srcs = np.sort(items.source.astype(str).unique())
ri = pd.Categorical(d['round'].astype(str), rounds).codes; si = pd.Categorical(d.source.astype(str), srcs).codes
N = np.zeros((len(fc), R, len(srcs))); np.add.at(N, (fi, ri, si), 1)
Q = np.zeros((R, len(srcs)))
np.add.at(Q, (pd.Categorical(items['round'].astype(str), rounds).codes, pd.Categorical(items.source.astype(str), srcs).codes), 1)
out = {'forecasters': len(fc), 'rounds': R, 'events': int(Q.sum()), 'density': N.sum() / (len(fc) * Q.sum())}
C = N.sum(2) / Q.sum(1); P = C > 0
out['entries'] = int(P.sum()); out['round_density'] = P.mean()
# chance that a forecaster who answered event e also answered another event e', weighting ordered event pairs equally
n = N.sum(2); q = Q.sum(1)
out['p_same_round'] = (n * (n - 1) / (q - 1)).sum() / n.sum()
lag = {}
for g in range(1, 21):
    lag[g] = (n[:, :-g] * C[:, g:]).sum() / n[:, :-g].sum()   # start from a random answer, then a random event g rounds later
out['p_by_lag'] = lag
tot = n.sum(1)
out['p_other_round'] = (tot[:, None] * n - n * n).sum() / (n.sum(1)[:, None] * q[None] - n * q).sum()
# same source vs other source, inside a round
a = (N * (N - 1)).sum() / (N * np.maximum(Q - 1, 0)).sum()
b = ((n[..., None] - N) * N).sum() / (N * (q[:, None] - Q)).sum()
out['p_same_round_same_topic'] = a; out['p_same_round_other_topic'] = b
# same source vs other source, across rounds
T = N.sum(1); num_s = (T[:, None] * N - N * N).sum(); den_s = (N * (Q.sum(0) - Q)).sum()
num_o = ((tot[:, None, None] - T[:, None]) * N).sum() - ((n[..., None] - N) * N).sum()
den_o = (N * ((Q.sum() - Q.sum(0)) - (q[:, None] - Q))).sum()
out['p_other_round_same_topic'] = num_s / den_s; out['p_other_round_other_topic'] = num_o / den_o
# coverage of each topic inside entered rounds
cov = np.where(P[..., None] & (Q > 0), N / np.maximum(Q, 1), np.nan)
out['topic_coverage'] = dict(zip(srcs, np.nanmean(cov, axis=(0, 1))))
out['entry_full95'] = float((C[P] >= .95).mean()); out['entry_hist'] = np.histogram(C[P], np.linspace(0, 1, 11))[0].tolist()
# variance of the 0/1 fill explained by group means
p0 = out['density']; tv = p0 * (1 - p0); w = Q / Q.sum()
row = (n.sum(1) / q.sum()); col = (N / np.where(Q, Q, 1)).mean(0)
out['r2_forecaster'] = row.var() / tv
out['r2_event_round'] = ((n.mean(0) / q - p0) ** 2 * q / q.sum()).sum() / tv
out['r2_forecaster_topic'] = ((T / Q.sum(0) - p0) ** 2 * Q.sum(0) / Q.sum()).sum(1).mean() / tv
out['r2_forecaster_round'] = ((C - p0) ** 2 * q / q.sum()).sum(1).mean() / tv
# pair overlap as share of the smaller record; and shared events
O = np.minimum(n[:, None], n[None]) if False else (n / np.sqrt(q)) @ (n / np.sqrt(q)).T
iu = np.triu_indices(len(fc), 1)
out['pairs_no_overlap'] = float((P.astype(float) @ P.T.astype(float) == 0)[iu].mean())
sm = np.minimum(tot[:, None], tot[None])
ov = (O / sm)[iu]; out['overlap_hist'] = np.histogram(ov, np.linspace(0, 1.0001, 11))[0].tolist()
# lifetimes and gaps
f = P.argmax(1); l = R - 1 - P[:, ::-1].argmax(1); span = l - f + 1; k = P.sum(1)
out['span_hist'] = np.bincount(span, minlength=R + 1).tolist(); out['rounds_hist'] = np.bincount(k, minlength=R + 1).tolist()
out['gapfree_among_multi'] = float((k == span)[k > 1].mean()); out['filled_in_span_multi'] = float((k.sum() - (k == 1).sum()) / span[k > 1].sum())
out['new_per_round'] = np.bincount(f, minlength=R).tolist(); out['field'] = P.sum(0).tolist(); out['multi'] = int((k > 1).sum())
# topic mix of each record: total variation distance between pairs
M = T / tot[:, None]; tvd = np.abs(M[:, None] - M[None]).sum(2)[iu] / 2
share = (P.astype(float) @ P.T.astype(float))[iu] > 0
out['topic_tvd'] = {'all': float(tvd.mean()), 'share_round': float(tvd[share].mean()), 'no_round': float(tvd[~share].mean()), 'over_half': float((tvd > .5).mean()), 'hist': np.histogram(tvd, np.linspace(0, 1, 21))[0].tolist()}
eras = np.maximum.reduceat(np.zeros(R), [0])
out['mix'] = {r: dict(zip(srcs, map(float, Q[i] / Q[i].sum()))) for i, r in enumerate(rounds)}
json.dump(out, open(sys.argv[2], 'w'), default=float)
for a, b in out.items():
    if a != 'mix': print(a, b)
