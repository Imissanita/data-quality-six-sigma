# The data here is made up, with a known number of defects.
import pandas as pd
import pymysql
import pytest

from control import find_alerts
from fmea import occurrence_score, rank
from load import TABLES, connect, load
from measure import count_defects, dpmo, p_chart, pareto, sigma_level


def make_data(folder):
    t = "2018-01-0{} 10:00:00"
    n = range(1, 9)
    orders = pd.DataFrame({
        "order_id": [f"o{i}" for i in n], "customer_id": [f"c{i}" for i in n], "order_status": "delivered",
        "order_purchase_timestamp": t.format(2), "order_approved_at": t.format(3),
        "order_delivered_carrier_date": t.format(4), "order_delivered_customer_date": t.format(6)})
    orders.loc[0, "order_delivered_customer_date"] = None       # M1
    orders.loc[1, "order_delivered_carrier_date"] = t.format(1)  # T1 and T3
    orders.loc[2, "order_delivered_customer_date"] = t.format(3)  # T2
    orders.loc[3, "customer_id"] = "nobody"                     # L1
    orders = pd.concat([orders, orders.tail(1)])                # D1
    items = pd.DataFrame({"order_id": [f"o{i}" for i in range(1, 8)] + ["ghost", "o1"],   # L2, D2, and o8 has none
                          "order_item_id": 1, "product_id": ["p1"] * 7 + ["p2", "p1"], "seller_id": "s1"})
    items.loc[1, "product_id"] = "ghost"                        # L3
    products = pd.DataFrame({"product_id": ["p1", "p2"], "product_category_name": ["toys", None],  # M4
                             "product_weight_g": [1, 2], "product_length_cm": [1, 1],
                             "product_height_cm": 1, "product_width_cm": 1})
    data = {
        "customers": pd.DataFrame({"customer_id": [f"c{i}" for i in n], "customer_state": "SP"}),
        "orders": orders, "items": items, "products": products,
        "payments": pd.DataFrame({"order_id": [f"o{i}" for i in n], "payment_value": 10}),
        "reviews": pd.DataFrame({"review_id": ["r1", "r1", "r2"], "order_id": ["o1", "o2", "o3"],  # D3
                                 "review_creation_date": t.format(7)}),
        "sellers": pd.DataFrame({"seller_id": ["s1"], "seller_state": ["SP"]})}
    for table, df in data.items():
        df.to_csv(folder / TABLES[table][0], index=False)


def test_every_defect_is_found(tmp_path):
    try:
        conn = connect("olist_quality_test")
    except pymysql.err.OperationalError:
        pytest.skip("MySQL is not running")
    make_data(tmp_path)
    load(conn, tmp_path)
    load(conn, tmp_path)      # loading again should not double the rows
    defects, weekly = count_defects(conn)
    conn.cursor().execute("DROP DATABASE olist_quality_test")
    found = defects.set_index("rule").defects.to_dict()
    # o8 is in the table twice, so its missing items count twice (L5)
    assert found == {"M1": 1, "M2": 0, "M3": 0, "M4": 1, "M5": 0, "D1": 1, "D2": 1, "D3": 1,
                     "T1": 1, "T2": 1, "T3": 1, "L1": 1, "L2": 1, "L3": 1, "L4": 0, "L5": 2, "L6": 0}
    assert str(weekly.week[0]) == "2018-01-01"      # Monday


def test_dpmo_and_sigma():
    assert dpmo(5, 1000) == 5000
    assert dpmo(0, 0) == 0
    assert sigma_level(3.4) == pytest.approx(6, abs=0.01)     # the well known value
    assert sigma_level(0) is None


def test_limits_change_with_sample_size():
    w = p_chart(pd.DataFrame({"n": [100, 400], "bad": [10, 40]}))
    assert w.upper.round(3).tolist() == [0.19, 0.145]     # 0.1 + 3*0.03 and 0.1 + 3*0.015
    assert w.lower.round(3).tolist() == [0.01, 0.055]
    assert not w.out.any()


def test_pareto():
    d = pd.DataFrame({"rule": ["a", "b", "c"], "defects": [10, 30, 0]})
    assert pareto(d).cumulative_pct.tolist() == [75, 100]


def test_rankings_can_disagree():
    f = pd.DataFrame({"rule": ["rare", "common"], "severity": [9, 4], "occurrence": [2, 8], "detection": [2, 5]})
    table = pd.DataFrame({"min_severity": [9], "min_occurrence": [1], "min_detection": [1], "priority": ["High"]})
    r = rank(f, table).set_index("rule")
    assert r.rpn.to_dict() == {"common": 160, "rare": 36}
    assert r.priority.to_dict() == {"common": "Low", "rare": "High"}
    assert r.disagrees_with["rare"] == "common"
    with pytest.raises(ValueError):
        rank(f.assign(severity=11), table)


def test_occurrence_score():
    assert [occurrence_score(x) for x in (0, 50, 1000, 200_000)] == [1, 2, 5, 10]


def test_alerts():
    defects = pd.DataFrame({"rule": ["x"], "description": ["test"], "defects": [230], "dpmo": [10000.0]})
    limits = pd.DataFrame({"rule": ["x"], "max_dpmo": [20000]})
    normal = pd.DataFrame({"rule": "x", "week": range(25), "n": 1000, "bad": 10})
    assert find_alerts(defects, normal, limits).empty
    normal.loc[24, "bad"] = 40
    assert find_alerts(defects, normal, limits).alert.tolist() == ["worse than usual"]
    assert "over limit" in find_alerts(defects, normal, limits.assign(max_dpmo=0)).alert.tolist()
