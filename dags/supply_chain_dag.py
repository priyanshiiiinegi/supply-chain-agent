"""Run the supply chain pipeline once a day."""
from datetime import datetime

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

with DAG(dag_id="supply_chain_pipeline", schedule="@daily",
         start_date=datetime(2026, 1, 1), catchup=False):
    BashOperator(
        task_id="run_pipeline",
        bash_command="cd /opt/project && "
                     "/home/airflow/pipeline-venv/bin/python src/pipeline.py",
    )
