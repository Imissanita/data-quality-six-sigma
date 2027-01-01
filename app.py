# Dashboard: python -m streamlit run app.py
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from fmea import rank, read_fmea
from load import HERE
from measure import OUT, dpmo, p_chart, pareto, sigma_level

st.set_page_config(page_title="Data quality", layout="wide")
st.title("Data quality with DMAIC")
st.caption("Olist Brazilian e-commerce data, 2016 to 2018")

if not os.path.exists(os.path.join(OUT, "defects.csv")):
    st.warning("Run load.py and measure.py first.")
    st.stop()

defects = pd.read_csv(os.path.join(OUT, "defects.csv"))
weekly = pd.read_csv(os.path.join(OUT, "weekly.csv"), parse_dates=["week"])
names = (defects.rule + " " + defects.description).set_axis(defects.rule)
define, measure, analyze, improve, control = st.tabs(["Define", "Measure", "Analyze", "Improve", "Control"])

with define:
    st.write("A defect is a row that breaks one of these rules. The SQL is in rules.sql.")
    st.dataframe(defects[["rule", "type", "description"]], hide_index=True, height=640)

with measure:
    total = dpmo(defects.defects.sum(), defects.opportunities.sum())
    sigma = sigma_level(total)
    a, b, c = st.columns(3)
    a.metric("Defects", f"{defects.defects.sum():,}")
    b.metric("Defects per million opportunities", f"{total:,.0f}")
    c.metric("Sigma level", "-" if sigma is None else f"{sigma:.2f}", help="Uses the usual 1.5 shift")
    st.dataframe(defects.sort_values("dpmo", ascending=False).round(0), hide_index=True, height=640)

with analyze:
    st.subheader("Pareto chart")
    top = pareto(defects)
    if top.empty:
        st.write("No defects found.")
    else:
        fig = go.Figure()
        fig.add_bar(x=top.rule, y=top.defects, name="Defects", marker_color="#3b7ea1",
                    hovertext=top.description)
        fig.add_scatter(x=top.rule, y=top.cumulative_pct, name="Cumulative %", yaxis="y2",
                        mode="lines+markers", line_color="#c4572e")
        fig.update_layout(yaxis_title="Defects", height=380, margin=dict(t=30, b=0), legend=dict(orientation="h", y=1.15),
                          yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 105], tickmode="linear", tick0=0, dtick=20, showgrid=False))
        st.plotly_chart(fig)
        st.caption(", ".join(f"{r.rule} = {r.description}" for r in top.head(5).itertuples()))

    st.subheader("Weekly p-chart")
    with_weeks = [r for r in top.rule if r in set(weekly.rule)]
    if with_weeks:
        rule = st.selectbox("Rule", with_weeks, format_func=names.get)
        w = p_chart(weekly[weekly.rule == rule])
        fig = go.Figure()
        fig.add_scatter(x=w.week, y=w.upper, name="Upper limit", line=dict(color="#999", dash="dash", shape="hvh"))
        fig.add_scatter(x=w.week, y=w.lower, name="Lower limit", line=dict(color="#999", dash="dash", shape="hvh"))
        fig.add_scatter(x=w.week, y=w.center, name="Average", line_color="#666")
        fig.add_scatter(x=w.week, y=w.p, name="Defect rate", mode="lines+markers", line_color="#3b7ea1",
                        customdata=w.n, hovertemplate="%{y:.2%} of %{customdata}")
        bad = w[w.out & w.enough_data]
        fig.add_scatter(x=bad.week, y=bad.p, name="Out of control", mode="markers",
                        marker=dict(color="#c4572e", size=11))
        fig.update_layout(yaxis_tickformat=".1%", height=400, margin=dict(t=30, b=0), legend=dict(orientation="h", y=1.15))
        st.plotly_chart(fig)
        st.write(f"{len(bad)} of {w.enough_data.sum()} weeks are out of control: "
                 f"{(bad.p > bad.upper).sum()} too high and {(bad.p < bad.lower).sum()} unusually low. "
                 f"{(~w.enough_data).sum()} weeks have too few rows to judge.")

with improve:
    st.write("Severity and detection scores are judgements, so change them if you disagree. "
             "Occurrence comes from the measured defect rate unless fmea.csv has a value.")
    f = read_fmea(defects)
    score = st.column_config.NumberColumn(min_value=1, max_value=10, step=1, required=True)
    edited = st.data_editor(
        f[["rule", "description", "severity", "occurrence", "detection", "effect", "possible_cause"]],
        hide_index=True, disabled=["rule", "description"],
        column_config={"severity": score, "occurrence": score, "detection": score})
    st.write("**Priority table.** The first line that fits is used, and anything else is Low. "
             "This is an example table, not the official AIAG-VDA one.")
    table = st.data_editor(pd.read_csv(os.path.join(HERE, "priority.csv")), hide_index=True, num_rows="dynamic",
                           column_config={"priority": st.column_config.SelectboxColumn(options=["High", "Medium", "Low"])})
    st.write("Changes here are only for you. To keep them, download the files and replace the ones in the project.")
    a, b = st.columns(2)
    a.download_button("Download fmea.csv", edited.drop(columns="description").to_csv(index=False), "fmea.csv")
    b.download_button("Download priority.csv", table.dropna().to_csv(index=False), "priority.csv")
    ranked = rank(edited, table.dropna())
    st.subheader("Ranking")
    st.dataframe(ranked[["rule", "description", "severity", "occurrence", "detection", "rpn", "priority",
                         "disagrees_with"]], hide_index=True, height=640)
    st.write(f"{(ranked.disagrees_with != '').sum()} risks are ranked differently by the two methods. "
             "RPN multiplies the scores, so a serious but rare problem can get a low number.")

with control:
    path = os.path.join(OUT, "alert_report.md")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            st.markdown(file.read())
    else:
        st.write("Run control.py to make the alert report.")
