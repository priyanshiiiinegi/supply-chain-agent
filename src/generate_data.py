"""Create synthetic supply chain data with deliberate errors."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)  # same data on every run
OUT = Path("data")
OUT.mkdir(exist_ok=True)


def save(name, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"{name}: {len(rows)} rows")


suppliers = [
    {"supplier_id": i, "name": f"Supplier {i}",
     "city": random.choice(["Delhi", "Pune", "Chennai", "Bengaluru"])}
    for i in range(1, 21)
]

orders, shipments = [], []
for i in range(1, 1001):
    ordered = date(2026, 1, 1) + timedelta(days=random.randint(0, 300))
    promised = ordered + timedelta(days=random.randint(3, 15))
    delivered = promised + timedelta(days=random.randint(-2, 6))
    orders.append({"order_id": i, "supplier_id": random.randint(1, 20),
                   "order_date": ordered, "quantity": random.randint(1, 500)})
    shipments.append({"shipment_id": i, "order_id": i,
                      "promised_date": promised, "delivery_date": delivered})

# Deliberate errors for the pipeline to catch
for row in random.sample(shipments, 30):
    row["delivery_date"] = ""          # missing value
for row in random.sample(orders, 20):
    row["quantity"] = -row["quantity"]  # invalid value
orders += random.sample(orders, 25)     # duplicate rows

save("suppliers.csv", suppliers)
save("orders.csv", orders)
save("shipments.csv", shipments)
