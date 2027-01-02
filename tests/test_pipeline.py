import pandas as pd
import pytest

from checks import check_columns
from pipeline import transform


def sample():
    orders = pd.DataFrame({"order_id": [1, 1, 2], "quantity": [5, 5, -3]})
    shipments = pd.DataFrame({
        "order_id": [1, 2],
        "promised_date": pd.to_datetime(["2026-01-05", "2026-01-05"]),
        "delivery_date": pd.to_datetime(["2026-01-08", "2026-01-06"])})
    return orders, shipments


def test_bad_and_duplicate_orders_are_removed():
    orders, shipments = transform(*sample())
    assert list(orders["order_id"]) == [1]
    assert list(shipments["order_id"]) == [1]


def test_days_late_is_calculated():
    _, shipments = transform(*sample())
    assert list(shipments["days_late"]) == [3]


def test_missing_column_is_rejected():
    df = pd.DataFrame({"supplier_id": [1], "name": ["A"]})
    with pytest.raises(ValueError, match="missing columns"):
        check_columns("suppliers", df)


def test_empty_file_is_rejected():
    df = pd.DataFrame(columns=["supplier_id", "name", "city"])
    with pytest.raises(ValueError, match="no rows"):
        check_columns("suppliers", df)
