# Self-Healing Supply Chain Data Pipeline

An ETL pipeline with an LLM agent that diagnoses failures and proposes fixes for human approval.

## How it works

```mermaid
flowchart LR
    A[CSV files] --> B[Quality checks] --> C[Clean and transform] --> D[(PostgreSQL)]
    E[Airflow on Docker] -->|daily| B
    B -->|failure| F[Agent: Gemini + inspection tools] --> G{Human approves?}
    G -->|yes| H[Apply fix and rerun]
```

The agent is run from the command line. It handles renamed columns, missing files, empty files, bad date formats and non-numeric quantities.

## Tech stack
Python, Pandas, PostgreSQL, Apache Airflow, Docker, Gemini API

## Setup
1. Create a PostgreSQL database named `supply_chain`.
2. Create `.env` with `DB_PASSWORD` and `GEMINI_API_KEY`.
3. Install libraries: `pip install pandas sqlalchemy psycopg2-binary python-dotenv google-genai`

## Run
```
python src/generate_data.py
python src/pipeline.py
python src/agent.py
```
Airflow: `docker compose up --build`, then open http://localhost:8080

## Safety
Proposed fixes are checked against the files, need approval in `agent.py`, and the existing file is backed up first.

## Evaluation
`python src/evaluate.py` injects 20 failures and applies fixes automatically.
**Results: in progress.**

## Limitations
The data is synthetic, and the test failures are types the agent was designed for.
