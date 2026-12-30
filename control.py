# CONTROL: run the checks again and write an alert report.
# Exit code is 1 if there is an alert, so a scheduler can notice it.
import os
import sys
from datetime import datetime

import pandas as pd

from load import HERE, connect
from measure import OUT, count_defects, p_chart


def find_alerts(defects, weekly, limits):
    alerts = []
    limit = limits.set_index("rule").max_dpmo
    for r in defects.itertuples():
        if r.rule in limit and r.dpmo > limit[r.rule]:
            alerts.append([r.rule, r.description, "over limit",
                           f"{r.defects:,} found, {r.dpmo:,.0f} per million (limit {limit[r.rule]:,})"])
        # compare the newest week with limits made from the weeks before it
        w = weekly[weekly.rule == r.rule].sort_values("week")
        old = w.iloc[:-1]
        if len(old) >= 20 and old.bad.sum() > 0:
            last = p_chart(w.tail(1), old.bad.sum() / old.n.sum()).iloc[0]
            if last.enough_data and last.p > last.upper:
                alerts.append([r.rule, r.description, "worse than usual",
                               f"week of {last.week}: {last.p:.2%}, normal is up to {last.upper:.2%}"])
    return pd.DataFrame(alerts, columns=["rule", "description", "alert", "details"])


def write_report(alerts, checked):
    lines = ["# Data quality alert report", "", f"Checked: {datetime.now():%Y-%m-%d %H:%M}",
             f"Rules checked: {checked}. Alerts: {len(alerts)}", ""]
    lines += [f"- **{a.rule} {a.description}** ({a.alert}): {a.details}" for a in alerts.itertuples()]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    defects, weekly = count_defects(connect())
    alerts = find_alerts(defects, weekly, pd.read_csv(os.path.join(HERE, "limits.csv")))
    report = write_report(alerts, len(defects))
    with open(os.path.join(OUT, "alert_report.md"), "w", encoding="utf-8") as f:
        f.write(report)
    print(report)
    sys.exit(1 if len(alerts) else 0)
