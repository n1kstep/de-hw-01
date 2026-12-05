"""Фиксированный Atom-пакет → STG → модели и проверки dbt → отметка успеха."""
from datetime import timedelta

import pendulum
from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="arxiv_etl",
    start_date=pendulum.datetime(2025, 10, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"execution_timeout": timedelta(minutes=10), "retry_delay": timedelta(seconds=10)},
    params={"batch_id": Param("batch_001", type="string", pattern="^[a-z0-9_]{1,64}$")},
    tags=["hw_2", "arxiv", "dbt"],
) as dag:
    task_env = {"BATCH_ID": "{{ params.batch_id }}"}
    load_batch = BashOperator(
        task_id="load_batch",
        bash_command='/opt/dbt-venv/bin/python /app/scripts/load_batch.py "$BATCH_ID"',
        env=task_env, append_env=True, retries=1, skip_on_exit_code=None,
    )
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command="/opt/dbt-venv/bin/dbt build --project-dir /app/dbt --profiles-dir /app/dbt",
        env=task_env, append_env=True, retries=0, skip_on_exit_code=None,
    )
    mark_complete = BashOperator(
        task_id="mark_complete",
        bash_command='/opt/dbt-venv/bin/python /app/scripts/mark_complete.py "$BATCH_ID"',
        env=task_env, append_env=True, retries=1, skip_on_exit_code=None,
    )
    load_batch >> dbt_build >> mark_complete
