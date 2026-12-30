# MEASURE and ANALYZE: count the defects and work out the weekly control limits.
import os
import re
from statistics import NormalDist

import pandas as pd

from load import HERE, connect

OUT = os.path.join(HERE, "output")


def read_rules():
    with open(os.path.join(HERE, "rules.sql"), encoding="utf-8") as f:
        text = f.read()
    rules = []
    for block in re.split(r"^-- rule: ", text, flags=re.M)[1:]:
        header, sql = block.split("\n", 1)
        code, kind, description = [x.strip() for x in header.split("|")]
        rules.append((code, kind, description, sql.strip().rstrip(";")))
    return rules


def dpmo(defects, opportunities):
    return defects / opportunities * 1_000_000 if opportunities else 0.0


def sigma_level(d):
    # the usual Six Sigma convention adds a 1.5 shift
    if d <= 0 or d >= 1_000_000:
        return None
    return NormalDist().inv_cdf(1 - d / 1_000_000) + 1.5


def count_defects(conn):
    cur = conn.cursor()
    rows, weeks = [], []
    for code, kind, description, sql in read_rules():
        cur.execute(f"SELECT COUNT(*), COALESCE(SUM(bad), 0) FROM ({sql}) r")
        n, bad = cur.fetchone()
        rows.append([code, kind, description, int(n), int(bad), dpmo(int(bad), int(n))])
        # weeks start on Monday
        cur.execute(f"""SELECT DATE_SUB(DATE(day), INTERVAL WEEKDAY(day) DAY) AS week, COUNT(*), SUM(bad)
                        FROM ({sql}) r WHERE day IS NOT NULL GROUP BY week ORDER BY week""")
        weeks += [[code, w, int(n), int(b)] for w, n, b in cur.fetchall()]
    defects = pd.DataFrame(rows, columns=["rule", "type", "description", "opportunities", "defects", "dpmo"])
    weekly = pd.DataFrame(weeks, columns=["rule", "week", "n", "bad"])
    return defects, weekly


def p_chart(weekly, p_bar=None):
    """Control limits for one rule. n changes every week, so the limits do too."""
    w = weekly.copy()
    if p_bar is None:
        p_bar = w.bad.sum() / w.n.sum()
    spread = 3 * (p_bar * (1 - p_bar) / w.n) ** 0.5
    w["p"] = w.bad / w.n
    w["center"] = p_bar
    w["upper"] = (p_bar + spread).clip(upper=1)
    w["lower"] = (p_bar - spread).clip(lower=0)
    w["out"] = (w.p > w.upper) | (w.p < w.lower)
    # the limits use a normal approximation, which is poor for small counts
    w["enough_data"] = w.n * p_bar >= 5
    return w


def pareto(defects):
    d = defects[defects.defects > 0].sort_values("defects", ascending=False)
    return d.assign(cumulative_pct=100 * d.defects.cumsum() / d.defects.sum())


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    defects, weekly = count_defects(connect())
    defects.to_csv(os.path.join(OUT, "defects.csv"), index=False)
    weekly.to_csv(os.path.join(OUT, "weekly.csv"), index=False)
    print(defects.round(1).to_string(index=False))
    total = dpmo(defects.defects.sum(), defects.opportunities.sum())
    sigma = sigma_level(total)
    print(f"\nAll rules: {defects.defects.sum()} defects in {defects.opportunities.sum()} opportunities")
    print(f"DPMO: {total:.0f}   Sigma level: {'-' if sigma is None else round(sigma, 2)}")
