
import json, pandas as pd, numpy as np, glob, os

sp = pd.read_parquet('/workspace/smallcap-universe/spread_panel.parquet')
print("spread_panel:", sp.shape, sp.columns.tolist(), "dates:", sp.date.min(), "to", sp.date.max())
print("spread_panel eps:", sp.ep.nunique(), "syms:", sp.sym.nunique())

be = pd.read_parquet('/workspace/smallcap-universe/bars_episodes.parquet', columns=['ep','symbol','date','open','high','low','close','volume'])
print("bars_episodes:", be.shape, "dates:", be.date.min(), "to", be.date.max())

ec = pd.read_parquet('/workspace/smallcap-universe/episodes_classified.parquet')
print("episodes_classified:", ec.shape, ec.columns.tolist())
print(ec['label'].value_counts().head(10).to_dict())

ca = json.load(open('/workspace/smallcap-universe/corp_actions.json'))
print("corp_actions keys:", {k: len(v) for k, v in ca.items()})
for k in ['forward_splits', 'spin_offs']:
    if k in ca and ca[k]:
        print(f"sample {k}:", ca[k][:2])

fidx = sorted(glob.glob('/workspace/strategy-scout-research/sources/area3c2_formidx/form_*.idx'))
print("formidx count:", len(fidx), "first:", os.path.basename(fidx[0]) if fidx else None, "last:", os.path.basename(fidx[-1]) if fidx else None)
