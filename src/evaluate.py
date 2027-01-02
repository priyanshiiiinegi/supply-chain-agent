"""Break the data in 20 ways and measure how often the agent fixes it."""
import csv
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

import agent


def edit(table, column, value, row):
    df = pd.read_csv(f"data/{table}.csv", dtype=str)
    df.loc[row, column] = value
    df.to_csv(f"data/{table}.csv", index=False)


def rename(table, old, new):
    df = pd.read_csv(f"data/{table}.csv", dtype=str)
    df.rename(columns={old: new}).to_csv(f"data/{table}.csv", index=False)


def empty(table):
    path = f"data/{table}.csv"
    pd.read_csv(path, nrows=0).to_csv(path, index=False)


def build_cases():
    """Each case: (label, how to break it, expected action, table)."""
    cases = []
    for table, old, new in [
            ("shipments", "delivery_date", "del_date"),
            ("shipments", "promised_date", "due_date"),
            ("shipments", "order_id", "order_ref"),
            ("orders", "quantity", "qty"),
            ("orders", "order_date", "ordered_on"),
            ("orders", "supplier_id", "vendor_id"),
            ("suppliers", "city", "location"),
            ("suppliers", "name", "supplier_name")]:
        cases.append((f"rename {old}", lambda t=table, o=old, n=new: rename(t, o, n),
                      "rename_column", table))
    for table in ["suppliers", "orders", "shipments"]:
        cases.append((f"missing {table}",
                      lambda t=table: Path(f"data/{t}.csv").unlink(),
                      "restore_file", table))
        cases.append((f"empty {table}", lambda t=table: empty(t),
                      "restore_file", table))
    for table, column, row in [("orders", "order_date", 5),
                               ("shipments", "promised_date", 10),
                               ("shipments", "delivery_date", 500)]:
        cases.append((f"bad date in {column}",
                      lambda t=table, c=column, r=row: edit(t, c, "15/03/2026", r),
                      "fix_dates", table))
    for value, row in [("ten", 5), ("N/A units", 100), ("five hundred", 700)]:
        cases.append((f"quantity '{value}'",
                      lambda v=value, r=row: edit("orders", "quantity", v, r),
                      "remove_bad_quantities", "orders"))
    return cases


def reset():
    subprocess.run([sys.executable, "src/generate_data.py"],
                   check=True, capture_output=True)


def save(done):
    with open("evaluation_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["case", "expected", "got", "correct"])
        writer.writeheader()
        writer.writerows(done.values())


def main():
    load_dotenv()
    reset()
    if agent.run_pipeline().returncode != 0:
        sys.exit("The pipeline fails on clean data. Fix that first.")
    agent.save_last_good()

    done = {}  # answered cases from earlier runs are kept
    if Path("evaluation_results.csv").exists():
        with open("evaluation_results.csv", newline="") as f:
            done = {r["case"]: r for r in csv.DictReader(f)
                    if not r["got"].startswith("error")}

    for label, break_data, action, table in build_cases():
        if label in done:
            continue
        reset()
        break_data()
        run = agent.run_pipeline()
        correct, got = False, "pipeline did not fail"
        if run.returncode != 0:
            try:
                fix = agent.diagnose(run.stderr[-3000:])
                got = fix.get("action")
                if got == action and fix.get("table") == table and agent.is_safe(fix):
                    agent.apply_fix(fix)
                    correct = agent.run_pipeline().returncode == 0
            except Exception as error:
                if "429" in str(error):
                    print("Rate limit reached. Run again later to continue.")
                    break
                if "503" in str(error):
                    print(f"SKIP  {label}  (server busy)")
                    continue
                got = f"error: {str(error)[:80]}"
        done[label] = {"case": label, "expected": action,
                       "got": got, "correct": correct}
        print(f"{'PASS' if correct else 'FAIL'}  {label}  ({got})")
        save(done)
        time.sleep(20)  # stay within per-minute limits

    passed = sum(str(r["correct"]) == "True" for r in done.values())
    print(f"\nPassed {passed} of {len(done)} answered cases "
          f"({len(build_cases()) - len(done)} still to run)")
    reset()
    agent.run_pipeline()  # leave the database clean


if __name__ == "__main__":
    main()
