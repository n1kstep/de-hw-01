from datetime import timedelta

import pendulum
from airflow import DAG
from airflow.models.param import Param
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="arxiv_analytics",
    start_date=pendulum.datetime(2025, 10, 1, tz="UTC"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    params={"batch_id": Param("batch_001", enum=["batch_001", "batch_002"])},
    default_args={
        "env": {"BATCH_ID": "{{ params.batch_id }}"},
        "append_env": True,
        "cwd": "/app/dbt/analytics",
        "execution_timeout": timedelta(minutes=10),
        "retries": 1,
        "retry_delay": timedelta(seconds=10),
    },
    tags=["hw3", "arxiv", "dbt"],
) as dag:
    dbt = "/opt/dbt-venv/bin/dbt"
    seed = BashOperator(task_id="dbt_seed", bash_command=f"{dbt} seed")
    build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{dbt} build --exclude arxiv_seed",
        retries=0,
    )
    complete = BashOperator(
        task_id="mark_complete",
        bash_command='/opt/dbt-venv/bin/python /app/scripts/mark_complete.py "$BATCH_ID"',
    )
    seed >> build >> complete
