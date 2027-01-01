# Data quality with Six Sigma

Live page: https://data-quality-six-sigma-site.vercel.app

This project treats bad data like a defect in a factory. It follows the DMAIC steps (Define, Measure, Analyze, Improve,
Control) on about 100,000 orders from the Brazilian online shop Olist.

It uses MySQL, pandas, Plotly and Streamlit.

## What came out

17 rules found 2,999 defects in about 1.6 million checks. That is 1,888 defects per million, or a sigma level of 4.40.

| Problem | Defects |
|---|---|
| Carrier picked up before payment was approved | 1,359 |
| Review ID used more than once | 814 |
| Product has no category | 610 |
| Carrier picked up before the order was placed | 166 |
| Delivered before the carrier picked it up | 23 |
| Everything else | 27 |

The first three are 93% of all defects.

The biggest problem is not spread evenly. Two weeks (16 April and 2 July 2018) had 53% of the cases. In the July week it was
34% of orders, and the average is 1.4%. Something unusual happened, but the data does not show what.

The links between orders, items, products, sellers and customers all work.

## How the steps are done

- Define: the rules are in `rules.sql`
- Measure: `measure.py` counts the defects
- Analyze: Pareto chart and weekly p-charts in the dashboard
- Improve: `fmea.py` ranks the risks by RPN and by a priority table, and shows where the two disagree
- Control: `control.py` checks everything again and writes an alert report

## Run it

1. Download the data from https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce and put the CSV files in `data`
2. Start MySQL. If it has a password, copy `.env.example` to `.env` and add it
3. Run:

```
pip install -r requirements.txt
python load.py
python measure.py
python control.py
python -m streamlit run app.py
```

The results are saved in `output`, so the dashboard opens without MySQL. To only see it, run the first and last command.

`python -m pytest` runs the tests.

The `site` folder has a web version of the results. `python make_site.py` updates its data.

## Things to keep in mind

- The tables have no keys on purpose. Keys would block the bad rows before they could be counted.
- The scores in `fmea.csv` and the limits in `limits.csv` are examples and can be changed.
- `priority.csv` is an example too. It is not the official AIAG-VDA table.
- Some rules overlap, so the total depends on which rules are used.
- A broken rule is not always a mistake. Goods can really be sent before payment is approved.
