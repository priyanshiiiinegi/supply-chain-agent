FROM apache/airflow:3.4.1

# A separate environment, so the pipeline's libraries don't clash with Airflow's
RUN python -m venv /home/airflow/pipeline-venv && \
    /home/airflow/pipeline-venv/bin/pip install --no-cache-dir \
    pandas sqlalchemy psycopg2-binary python-dotenv
