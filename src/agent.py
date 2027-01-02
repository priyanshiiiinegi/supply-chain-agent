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


def file_columns():
    return {name: list(pd.read_csv(f"data/{name}.csv", nrows=0).columns)
            for name in REQUIRED}


def diagnose(error):
    prompt = f"""A data pipeline failed.
Error log:
{error}
Expected columns: {json.dumps(REQUIRED)}
Columns in the files now: {json.dumps(file_columns())}

Reply with JSON only, with these keys:
"cause": one short sentence,
"action": "rename_column" or "none",
"table", "old_name", "new_name": strings (empty if action is "none")."""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    reply = client.models.generate_content(
        model=MODEL, contents=prompt,
        config={"response_mime_type": "application/json"})
    return json.loads(reply.text)


def is_safe(fix):
    """Never trust the model blindly: check the proposal against the files."""
    table = fix.get("table")
    if fix.get("action") != "rename_column" or table not in REQUIRED:
        return False
    columns = file_columns()[table]
    return (fix.get("old_name") in columns
            and fix.get("new_name") in REQUIRED[table]
            and fix.get("new_name") not in columns)


def apply_fix(fix):
    path = Path("data") / f"{fix['table']}.csv"
    shutil.copy(path, f"{path}.bak")  # backup first
    df = pd.read_csv(path)
    df.rename(columns={fix["old_name"]: fix["new_name"]}).to_csv(path, index=False)


def main():
    load_dotenv()
    result = run_pipeline()
    if result.returncode == 0:
        print("Pipeline ran successfully. Nothing to fix.")
        return

    print("Pipeline failed. Asking the agent...")
    fix = diagnose(result.stderr[-3000:])
    print("Cause:", fix.get("cause"))

    if not is_safe(fix):
        print("No safe automatic fix. Please check it yourself.")
        return

    print(f"Proposed fix: in {fix['table']}, rename "
          f"'{fix['old_name']}' to '{fix['new_name']}'")
    if input("Apply this fix? (y/n): ").strip().lower() != "y":
        print("Nothing changed.")
        return

    apply_fix(fix)
    ok = run_pipeline().returncode == 0
    print("Fixed. Pipeline succeeded." if ok else "Still failing. Check the log.")


if __name__ == "__main__":
    main()
