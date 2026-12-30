# Load the Olist CSV files into MySQL.
# The tables have no primary or foreign keys on purpose. Keys would reject
# the bad rows, and the bad rows are what this project wants to count.
import os
import sys

import pandas as pd
import pymysql
from dotenv import load_dotenv

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, ".env"))

# table: (file, {column: MySQL type}, columns to index)
TABLES = {
    "customers": ("olist_customers_dataset.csv",
                  {"customer_id": "CHAR(32)", "customer_state": "CHAR(2)"}, ["customer_id"]),
    "orders": ("olist_orders_dataset.csv",
               {"order_id": "CHAR(32)", "customer_id": "CHAR(32)", "order_status": "VARCHAR(20)",
                "order_purchase_timestamp": "DATETIME", "order_approved_at": "DATETIME",
                "order_delivered_carrier_date": "DATETIME", "order_delivered_customer_date": "DATETIME"},
               ["order_id"]),
    "items": ("olist_order_items_dataset.csv",
              {"order_id": "CHAR(32)", "order_item_id": "INT", "product_id": "CHAR(32)",
               "seller_id": "CHAR(32)"}, ["order_id"]),
    "payments": ("olist_order_payments_dataset.csv",
                 {"order_id": "CHAR(32)", "payment_value": "DECIMAL(10,2)"}, ["order_id"]),
    "reviews": ("olist_order_reviews_dataset.csv",
                {"review_id": "CHAR(32)", "order_id": "CHAR(32)", "review_creation_date": "DATETIME"},
                ["review_id", "order_id"]),
    "products": ("olist_products_dataset.csv",
                 {"product_id": "CHAR(32)", "product_category_name": "VARCHAR(100)",
                  "product_weight_g": "DOUBLE", "product_length_cm": "DOUBLE",
                  "product_height_cm": "DOUBLE", "product_width_cm": "DOUBLE"}, ["product_id"]),
    "sellers": ("olist_sellers_dataset.csv",
                {"seller_id": "CHAR(32)", "seller_state": "CHAR(2)"}, ["seller_id"]),
}


def connect(name=None):
    name = name or os.getenv("DB_NAME", "olist_quality")
    conn = pymysql.connect(host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", 3306)),
                           user=os.getenv("DB_USER", "root"), password=os.getenv("DB_PASSWORD", ""))
    conn.cursor().execute(f"CREATE DATABASE IF NOT EXISTS `{name}`")
    conn.select_db(name)
    return conn


def load(conn, folder):
    cur = conn.cursor()
    counts = {}
    for table, (file, columns, indexes) in TABLES.items():
        df = pd.read_csv(os.path.join(folder, file), usecols=list(columns), dtype=str)[list(columns)]
        for col, kind in columns.items():
            if kind == "DATETIME":
                parsed = pd.to_datetime(df[col], errors="coerce")
                unreadable = parsed.isna() & df[col].notna()
                if unreadable.any():
                    print(f"  {table}.{col}: {unreadable.sum()} dates could not be read, counted as missing")
                df[col] = parsed.dt.strftime("%Y-%m-%d %H:%M:%S")
        df = df.astype(object).where(df.notna(), None)

        cur.execute(f"DROP TABLE IF EXISTS {table}")
        cols = ", ".join(f"{c} {t} NULL" for c, t in columns.items())
        keys = "".join(f", INDEX ({c})" for c in indexes)
        cur.execute(f"CREATE TABLE {table} ({cols}{keys})")
        sql = f"INSERT INTO {table} VALUES ({', '.join(['%s'] * len(columns))})"
        rows = df.values.tolist()
        for i in range(0, len(rows), 10000):
            cur.executemany(sql, rows[i:i + 10000])
        counts[table] = len(rows)
    conn.commit()
    return counts


if __name__ == "__main__":
    data = os.path.join(HERE, "data")
    missing = [t[0] for t in TABLES.values() if not os.path.exists(os.path.join(data, t[0]))]
    if missing:
        sys.exit("Put these files in the data folder first:\n  " + "\n  ".join(missing))
    db = connect()
    for table, n in load(db, data).items():
        print(f"{table}: {n} rows")
