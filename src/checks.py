"""Data quality checks for the pipeline."""
import logging

REQUIRED = {
    "suppliers": ["supplier_id", "name", "city"],
    "orders": ["order_id", "supplier_id", "order_date", "quantity"],
    "shipments": ["shipment_id", "order_id", "promised_date", "delivery_date"],
}


def check_columns(name, df):
    """Stop the pipeline if the file is empty or a column is missing."""
    if df.empty:
        raise ValueError(f"{name}: file has no rows")
    missing = [c for c in REQUIRED[name] if c not in df.columns]
    if missing:
        raise ValueError(f"{name}: missing columns {missing}; "
                         f"found {list(df.columns)}")


def report_problems(orders, shipments):
    """Log how many bad rows the raw data contains."""
    logging.warning("Duplicate orders: %d",
                    orders.duplicated(subset="order_id").sum())
    logging.warning("Rows with invalid quantity: %d",
                    (orders["quantity"] <= 0).sum())
    logging.warning("Missing delivery dates: %d",
                    shipments["delivery_date"].isna().sum())
