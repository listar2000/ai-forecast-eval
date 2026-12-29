"""Small numbers the slides need that the other scripts do not print. Usage: python -I deck_numbers.py D/panel.parquet D/humans.parquet D/skill_models.csv W out.json"""
import sys, json
import numpy as np, pandas as pd
d = pd.read_parquet(sys.argv[1], columns=['fc', 'item', 'round', 'source', 'bot', 'imputed', 'forecast']); d = d[~d.bot]
r = d[~d.imputed]; o = {}
o['forecasters_per_event'] = np.percentile(r.groupby('item', observed=True).size(), [5, 25, 50, 75, 95]).tolist()
o['events_per_forecaster'] = np.percentile(r.groupby('fc', observed=True).size(), [5, 25, 50, 75, 95]).tolist()
med = r.groupby('item', observed=True).forecast.median(); ins = (med > .35) & (med < .65)
R = r.drop_duplicates('item').set_index('item')['round'].astype(str); n = r.groupby('item', observed=True).size()
ent = r.groupby(['fc', 'round'], observed=True).size().reset_index()['round'].astype(str).value_counts(); poss = R.map(ent)
o['ai_inside'], o['ai_outside'] = [float(n[k].sum() / poss.reindex(n.index)[k].sum()) for k in (ins[ins].index, ins[~ins].index)]; o['ai_inside_events'] = int(ins.sum())
h = pd.read_parquet(sys.argv[2]).groupby(['grp', 'user_id', 'source', 'id']).forecast.mean().reset_index()
m = h[h.grp == 'public'].groupby('id').forecast.median(); i2 = (m > .35) & (m < .65)
for g in ('public', 'super'):
    x = h[h.grp == g]; U = x.user_id.nunique(); c = x.groupby('id').size().reindex(m.index, fill_value=0) / U; o[g + '_inside'], o[g + '_outside'], o[g + '_n'] = float(c[i2].mean()), float(c[~i2].mean()), int(i2.sum())
    nt = x.groupby(['user_id', 'source']).size().unstack(fill_value=0); Q = h.groupby('source').id.nunique().reindex(nt.columns); k = nt.sum(1); J = len(m)
    o[g + '_p_same_topic'] = float((nt * (nt - 1)).to_numpy().sum() / (nt * (Q - 1)).to_numpy().sum()); o[g + '_p_other_topic'] = float((nt.mul(-1).add(k, axis=0) * nt).to_numpy().sum() / (nt * (J - Q)).to_numpy().sum())
s = pd.read_csv(sys.argv[3]); o['real_fe'] = (s.fe - s.fe.median()).round(5).tolist(); s3 = s[s.rounds >= 3]; o['iqr_real'] = float(np.subtract(*np.percentile(s.fe, [75, 25]))); o['iqr_real_3plus'] = float(np.subtract(*np.percentile(s3.fe, [75, 25])))
C = json.load(open(sys.argv[4] + '/spec.json')); risk = (np.array(C['repo_a']) ** 2 + np.array(C['repo_b']) ** 2) / 2; o['repo_risk'] = (risk - np.median(risk)).tolist(); o['iqr_repo'] = float(np.subtract(*np.percentile(risk, [75, 25])))
c = np.array(C['corr'])[np.triu_indices(6, 1)]; o['topic_corr_mean'] = float(c.mean()); print('topic corr', c.round(2))
json.dump(o, open(sys.argv[5], 'w')); print({k: v for k, v in o.items() if k not in ('real_fe', 'repo_risk')})
