"""Rebuild pincodes.js from the India Post 'All India _ Pincode' CSV.

Usage: python scripts/build_pincodes.py "path/to/All India _ Pincode.csv"

One row per pincode: drop NA and out-of-India coordinates, then points more than 0.3 deg from the
pincode median, and average the rest. Keep this rule identical to reducePins() in index.html.
"""
import json
import sys

import pandas as pd

src = sys.argv[1] if len(sys.argv) > 1 else "All India _ Pincode.csv"
p = pd.read_csv(src, dtype=str)
pin_col = next(c for c in p.columns if c.strip().lower() in ("pincode", "shipping pincode", "pin code"))
p["pin"] = p[pin_col].str.strip()
p = p[p.pin.str.fullmatch(r"\d{6}", na=False)]
p["lat"] = pd.to_numeric(p.latitude, errors="coerce")
p["lon"] = pd.to_numeric(p.longitude, errors="coerce")
v = p[p.lat.between(6, 37.6) & p.lon.between(68, 97.6)]

out = []
for pin, g in v.groupby("pin"):
    ml, mo = g.lat.median(), g.lon.median()
    k = g[(abs(g.lat - ml) <= 0.3) & (abs(g.lon - mo) <= 0.3)]
    if len(k) == 0:
        k = g
    out.append((pin, round(k.lat.mean(), 5), round(k.lon.mean(), 5)))
o = pd.DataFrame(out, columns=["pin", "lat", "lon"])

first_mode = lambda s: s.mode().iat[0] if len(s.mode()) else ""
meta = p.groupby("pin").agg(state=("statename", first_mode), district=("district", first_mode))
o = o.join(meta, on="pin").fillna("")

states = sorted(o.state.unique())
dists = sorted(o.district.unique())
si = {s: i for i, s in enumerate(states)}
di = {d: i for i, d in enumerate(dists)}
rows = "|".join(f"{r.pin},{r.lat},{r.lon},{si[r.state]},{di[r.district]}" for r in o.itertuples())
js = (
    "/* Default pincode master: built from 'All India _ Pincode' (India Post). One row per pincode: mean of "
    "post-office coords after dropping out-of-India values and points >0.3deg from the pincode median. */\n"
    f"window.PINCODE_DEFAULT={{states:{json.dumps(states)},districts:{json.dumps(dists)},rows:\"{rows}\"}};\n"
)
open("pincodes.js", "w", encoding="utf-8").write(js)
print(f"{len(o)} pincodes written to pincodes.js ({len(js) // 1024} KB)")
