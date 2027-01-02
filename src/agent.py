"""Diagnose a pipeline failure with an LLM and fix it after human approval."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from google import genai

from checks import REQUIRED

MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")


def run_pipeline():
    return subprocess.run([sys.executable, "src/pipeline.py"],
                          capture_output=True, text=True)


def list_files() -> list[str]:
    """List the files in the data folder."""
    return [p.name for p in Path("data").glob("*.csv")]


def read_columns(table: str) -> list[str]:
    """Get the column names of one table."""
    return list(pd.read_csv(f"data/{table}.csv", nrows=0).columns)


def find_bad_values(table: str) -> dict:
    """Count rows, badly formatted dates and non-numeric quantities."""
    df = pd.read_csv(f"data/{table}.csv", dtype=str)
    report = {"rows": len(df)}
    for column in df.columns:
        values = df[column].dropna()
        if column.endswith("_date"):
            bad = values[~values.str.fullmatch(r"\d{4}-\d{2}-\d{2}")]
        elif column == "quantity":
            bad = values[pd.to_numeric(values, errors="coerce").isna()]
        else:
            continue
        if len(bad):
            report[column] = {"count": len(bad), "examples": list(bad[:3])}
    return report


def diagnose(error):
    prompt = f"""A data pipeline failed. Use the tools to investigate.
Error log:
{error}
Expected columns: {json.dumps(REQUIRED)}

Then reply with JSON only, with these keys:
"cause": one short sentence,
"action": "rename_column", "restore_file" (missing or empty file),
"fix_dates", "remove_bad_quantities" or "none",
"table": the table name, "old_name", "new_name": only for rename_column."""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    reply = client.models.generate_content(
        model=MODEL, contents=prompt,
        config={"tools": [list_files, read_columns, find_bad_values]})
    text = reply.text
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def is_safe(fix):
    """Never trust the model blindly: check the proposal against the files."""
    table, action = fix.get("table"), fix.get("action")
    if table not in REQUIRED:
        return False
    path = Path("data") / f"{table}.csv"
    if action == "restore_file":
        return (Path("data/last_good") / path.name).exists()
    if not path.exists():
        return False
    if action == "rename_column":
        columns = read_columns(table)
        return (fix.get("old_name") in columns
                and fix.get("new_name") in REQUIRED[table]
                and fix.get("new_name") not in columns)
    if action == "fix_dates":
        return any(c.endswith("_date") for c in find_bad_values(table))
    if action == "remove_bad_quantities":
        return "quantity" in find_bad_values(table)
    return False


def apply_fix(fix):
    path = Path("data") / f"{fix['table']}.csv"
    if path.exists():
        shutil.copy(path, f"{path}.bak")  # backup first
    action = fix["action"]
    if action == "restore_file":
        shutil.copy(Path("data/last_good") / path.name, path)
        return
    df = pd.read_csv(path, dtype=str)
    if action == "rename_column":
        df = df.rename(columns={fix["old_name"]: fix["new_name"]})
    elif action == "fix_dates":  # accepts DD/MM/YYYY only, never guesses
        for column in [c for c in df.columns if c.endswith("_date")]:
            slashed = df[column].str.fullmatch(r"\d{2}/\d{2}/\d{4}", na=False)
            converted = pd.to_datetime(df.loc[slashed, column], format="%d/%m/%Y")
            df.loc[slashed, column] = converted.dt.strftime("%Y-%m-%d")
    else:
        bad = pd.to_numeric(df["quantity"], errors="coerce").isna()
        df[bad].to_csv(f"data/rejected_{fix['table']}.csv", index=False)
        df = df[~bad]
    df.to_csv(path, index=False)


def save_last_good():
    """Keep a copy of files that worked, to restore from later."""
    Path("data/last_good").mkdir(exist_ok=True)
    for name in REQUIRED:
        shutil.copy(f"data/{name}.csv", f"data/last_good/{name}.csv")


def main():
    load_dotenv()
    result = run_pipeline()
    if result.returncode == 0:
        save_last_good()
        print("Pipeline ran successfully. Nothing to fix.")
        return

    print("Pipeline failed. Asking the agent...")
    fix = diagnose(result.stderr[-3000:])
    print("Cause:", fix.get("cause"))

    if not is_safe(fix):
        print("No safe automatic fix. Please check it yourself.")
        return

    print("Proposed fix:", {k: v for k, v in fix.items() if v and k != "cause"})
    if fix["action"] == "restore_file":
        print("Note: this restores older data from the last successful run.")
    if input("Apply this fix? (y/n): ").strip().lower() != "y":
        print("Nothing changed.")
        return

    apply_fix(fix)
    ok = run_pipeline().returncode == 0
    print("Fixed. Pipeline succeeded." if ok else "Still failing. Check the log.")


if __name__ == "__main__":
    main()
