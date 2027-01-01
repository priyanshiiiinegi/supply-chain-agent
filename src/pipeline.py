"""Clean the supply chain CSV files and load them into PostgreSQL."""
import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine


def extract():
    suppliers = pd.read_csv("data/suppliers.csv")
    orders = pd.read_csv("data/orders.csv", parse_dates=["order_date"])
    shipments = pd.read_csv("data/shipments.csv",
                            parse_dates=["promised_date", "delivery_date"])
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
                     host="localhost", port=5432, database="supply_chain")
    engine = create_engine(url)
    with engine.begin() as conn:  # all tables load, or none do
        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="replace", index=False)
            print(f"Loaded {name}: {len(df)} rows")


def main():
    suppliers, orders, shipments = extract()
    orders, shipments = transform(orders, shipments)
    load({"suppliers": suppliers, "orders": orders, "shipments": shipments})


if __name__ == "__main__":
    main()
