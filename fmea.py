# IMPROVE: rank the risks in two ways and show where the rankings disagree.
import os

import pandas as pd

from load import HERE

LEVEL = {"High": 3, "Medium": 2, "Low": 1}
SCORES = ["severity", "occurrence", "detection"]

# Scale chosen for this project: defect rate (per million) needed for each occurrence score.
OCCURRENCE = [(100_000, 10), (50_000, 9), (20_000, 8), (10_000, 7), (5_000, 6),
              (1_000, 5), (500, 4), (100, 3), (0, 2)]


def occurrence_score(d):
    if d <= 0:
        return 1
    return next(score for limit, score in OCCURRENCE if d >= limit)


def get_priority(row, table):
    # first line that fits wins, anything else is Low
    for line in table.itertuples():
        if (row.severity >= line.min_severity and row.occurrence >= line.min_occurrence
                and row.detection >= line.min_detection):
            return line.priority
    return "Low"


def read_fmea(defects):
    f = pd.read_csv(os.path.join(HERE, "fmea.csv"))
    f = f.merge(defects[["rule", "description", "defects", "dpmo"]], on="rule")
    # an empty occurrence is filled in from the measured defect rate
    f["occurrence"] = f.occurrence.fillna(f.dpmo.map(occurrence_score)).astype(int)
    return f


def rank(f, table):
    if not f[SCORES].isin(range(1, 11)).all().all():
        raise ValueError("Scores must be whole numbers from 1 to 10")
    if not table.priority.isin(LEVEL).all():
        raise ValueError("Priority must be High, Medium or Low")
    f = f.copy()
    f["rpn"] = f.severity * f.occurrence * f.detection
    f["priority"] = [get_priority(r, table) for r in f.itertuples()]
    level = f.priority.map(LEVEL)
    # disagreement: another risk has a lower RPN but a higher priority, or the opposite
    f["disagrees_with"] = [
        ", ".join(f.rule[((f.rpn < r.rpn) & (level > LEVEL[r.priority]))
                         | ((f.rpn > r.rpn) & (level < LEVEL[r.priority]))])
        for r in f.itertuples()]
    return f.sort_values("rpn", ascending=False).reset_index(drop=True)
