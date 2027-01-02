"""Clean the supply chain CSV files and load them into PostgreSQL."""
import logging
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine

from checks import check_columns, report_problems


def extract():
    tables = {}
    for name in ["suppliers", "orders", "shipments"]:
        tables[name] = pd.read_csv(f"data/{name}.csv")
        check_columns(name, tables[name])

    suppliers, orders, shipments = tables.values()
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    for column in ["promised_date", "delivery_date"]:
        shipments[column] = pd.to_datetime(shipments[column])
    return suppliers, orders, shipments


def transform(orders, shipments):
    # 1. Remove duplicate orders
    orders = orders.drop_duplicates(subset="order_id")
    # 2. Remove orders with an invalid quantity
    orders = orders[orders["quantity"] > 0]
    # 3. Remove shipments with no delivery date
    shipments = shipments.dropna(subset=["delivery_date"])
    # 4. Remove shipments whose order was rejected
    shipments = shipments[shipments["order_id"].isin(orders["order_id"])].copy()
    # 5. Add a useful column: days late (0 means on time or early)
    delay = shipments["delivery_date"] - shipments["promised_date"]
    shipments["days_late"] = delay.dt.days.clip(lower=0)
    return orders, shipments


def load(tables):
    load_dotenv()
    url = URL.create("postgresql+psycopg2", username="postgres",
                     password=os.environ["DB_PASSWORD"],
                     host=os.getenv("DB_HOST", "localhost"), port=5432, database="supply_chain")
    engine = create_engine(url)
    with engine.begin() as conn:  # all tables load, or none do
        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="replace", index=False)
            logging.info("Loaded %s: %d rows", name, len(df))


def main():
    Path("logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler("logs/pipeline.log"),
                  logging.StreamHandler()])
    try:
        suppliers, orders, shipments = extract()
        report_problems(orders, shipments)
        orders, shipments = transform(orders, shipments)
        load({"suppliers": suppliers, "orders": orders,
              "shipments": shipments})
        logging.info("Pipeline finished successfully")
    except Exception:
        logging.exception("Pipeline failed")
        raise


if __name__ == "__main__":
    main()
