"""Manual reference DAG: bounded synthetic rice source -> Spark -> Gold."""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from etl.pipelines.batch import run_batch
from etl.pipelines.warehouse import run_warehouse

with DAG(
    "rice_batch_warehouse",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args={"owner": "data-engineering", "retries": 1, "retry_delay": timedelta(seconds=10)},
    tags=["rice", "synthetic-reference", "batch", "warehouse"],
) as dag:
    ingest = PythonOperator(task_id="rice_batch", python_callable=run_batch, execution_timeout=timedelta(minutes=10))
    publish = PythonOperator(
        task_id="publish_warehouse", python_callable=run_warehouse, execution_timeout=timedelta(minutes=5)
    )
    ingest >> publish
