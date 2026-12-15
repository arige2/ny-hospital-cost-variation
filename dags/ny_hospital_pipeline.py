"""Airflow DAG: SPARCS download -> Snowflake load -> dbt build -> CSV export."""
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator

REPO = str(Path(__file__).resolve().parents[1])
PY = ".venv/bin/python"
LOAD_ENV = "set -a && . ./.env && set +a"

default_args = {
    "owner": "sai",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="ny_hospital_pipeline",
    description="NY SPARCS 2023 -> Snowflake -> dbt -> Power BI CSV extracts",
    start_date=datetime(2026, 12, 1),
    schedule="0 6 * * 1",
    catchup=False,
    default_args=default_args,
    tags=["p4", "snowflake", "dbt"],
) as dag:

    ingest = BashOperator(
        task_id="ingest_sparcs",
        bash_command=f"{PY} src/ingest_sparcs.py",
        cwd=REPO,
    )

    load = BashOperator(
        task_id="load_snowflake",
        bash_command=f"{PY} src/load_snowflake.py",
        cwd=REPO,
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{LOAD_ENV} && cd dbt && ../.venv/bin/dbt build --profiles-dir .",
        cwd=REPO,
    )

    export = BashOperator(
        task_id="export_marts",
        bash_command=f"PYTHONPATH=src {PY} src/export_marts.py",
        cwd=REPO,
    )

    ingest >> load >> dbt_build >> export
