# Makes site/data.js from the files in output/. Run it after measure.py.
import json
import os

import pandas as pd

from fmea import read_fmea
from load import HERE
from measure import OUT, dpmo, sigma_level

defects = pd.read_csv(os.path.join(OUT, "defects.csv"))
weekly = pd.read_csv(os.path.join(OUT, "weekly.csv"))
total = dpmo(defects.defects.sum(), defects.opportunities.sum())
data = {
    "orders": int(defects.opportunities[defects.rule == "D1"].iloc[0]), "dpmo": total, "sigma": sigma_level(total),
    "defects": defects.to_dict("records"),
    "weekly": {r: g[["week", "n", "bad"]].values.tolist() for r, g in weekly.groupby("rule")},
    "fmea": read_fmea(defects)[["rule", "description", "severity", "occurrence", "detection"]].to_dict("records"),
    "priority": pd.read_csv(os.path.join(HERE, "priority.csv")).values.tolist()}
with open(os.path.join(HERE, "site", "data.js"), "w", encoding="utf-8") as f:
    f.write("const DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
