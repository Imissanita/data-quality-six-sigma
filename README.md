# Data quality with Six Sigma

I treat bad data as a defect and use the DMAIC steps to find it, measure it and keep
it under control. The data is the
[Olist Brazilian e-commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
from Kaggle.

## Steps

- **Define:** 17 rules in `rules.sql` for missing values, duplicates, impossible dates and broken links
- **Measure:** `measure.py` counts defects with SQL and calculates defects per million opportunities (DPMO)
- **Analyze:** Pareto chart and weekly p-charts. The limits change each week because the number of orders changes
- **Improve:** `fmea.py` ranks the risks by RPN and by a priority table, and shows where they disagree
- **Control:** `control.py` runs the checks again and writes an alert report

## How to run

Put the Olist CSV files in `data`, start MySQL (8, or MariaDB 10.4+), then:

    pip install -r requirements.txt
    python load.py
    python measure.py
    python control.py
    python -m streamlit run app.py

If MySQL has a password, copy `.env.example` to `.env` and write it there.
Run the tests with `python -m pytest`.

## Results

17 rules on 99,441 orders: 2,999 defects in 1,588,775 opportunities. That is 1,888 DPMO, or a sigma level of 4.40.

| Rule | Defects | DPMO |
|---|---|---|
| T3 Carrier picked up before payment was approved | 1,359 | 13,918 |
| D3 Review ID appears more than once | 814 | 8,204 |
| M4 Product has no category | 610 | 18,512 |
| T1 Carrier picked up before the order was placed | 166 | 1,700 |
| T2 Delivered before the carrier picked it up | 23 | 238 |
| All other rules | 27 | |

- The first three rules make up 92.8% of all defects.
- T3 is not spread evenly. The weeks of 16 April and 2 July 2018 had 716 of the 1,359 cases (53%). In the July week
  it was 34% of orders, against an average of 1.4%. This looks like a special cause, but the data does not say what it was.
- On the T3 p-chart, 8 weeks are above the upper limit and 42 are below the lower one. The two bad weeks pull the
  average up, so normal weeks look unusually good.
- All 166 orders in T1 are also in T3.
- Every link between orders, items, products, sellers and customers works. One delivered order has no payment.
- RPN puts T3 first (196, Medium). The priority table puts T1 (180) and L6 (80) higher, because they are more severe.
- The control step gives 6 alerts.

## Notes

- The tables have no keys. Keys would block the bad rows before I could count them.
- Severity and detection scores are example judgements. The occurrence scale and the limits in `limits.csv` are
  also chosen for this project, not an industry standard.
- `priority.csv` is an example. It is not the official AIAG-VDA Action Priority table.
- The rules overlap (a bad pickup date can break T1 and T3), so total DPMO depends on which rules are used.
- p-charts assume that orders are independent. Weeks with very few expected defects are not judged.
- A broken rule is not always a mistake. Goods can really be sent before payment is approved (T3).
