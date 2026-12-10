"""process_web_log_python · Stage 5b (alternative version, PythonOperator).

The same pipeline as process_web_log.py, written as Python functions.
It has its own DAG id, because DAG ids must be unique across the dags folder;
a new DAG starts paused, so it only runs when someone unpauses or triggers it.
"""
from datetime import datetime, timedelta
import os
import tarfile

from airflow.models import DAG
from airflow.operators.python import PythonOperator

STAGING = os.environ.get("CAPSTONE_STAGING", "/home/project/airflow/dags/capstone")
INPUT_LOG = os.path.join(STAGING, "accesslog.txt")
EXTRACTED_DATA = os.path.join(STAGING, "extracted_data.txt")
TRANSFORMED_DATA = os.path.join(STAGING, "transformed_data.txt")
LOADED_DATA = os.path.join(STAGING, "weblog.tar")
EXCLUDED_IP = "198.46.149.143"

default_args = {
    "owner": "Santiago Burgos",
    "start_date": datetime(2026, 12, 7),
    "email": ["your_email@example.com"],
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

dag = DAG(
    "process_web_log_python",
    default_args=default_args,
    description="Daily (Python version): extract IPs from the web log, drop 198.46.149.143, archive to weblog.tar",
    schedule=timedelta(days=1),
    catchup=False,
)


def extract_data():
    """First field of every line: split once at the first whitespace.

    pandas.read_csv(sep=r"\\s+") lost a line here: line 8899 has an unclosed
    quote, so pandas swallowed line 8900 into it. split() ignores quotes.
    """
    ip_address = []
    with open(INPUT_LOG, "r", encoding="utf-8") as in_f:
        for line in in_f:
            ip = line.split(maxsplit=1)[0]
            ip_address.append(ip)
    with open(EXTRACTED_DATA, "w", encoding="utf-8") as out_f:   # "w": idempotent
        for ip in ip_address:
            out_f.write(f"{ip}\n")


def transform_data():
    """Drop every line that is exactly EXCLUDED_IP.

    strip() on the way in (the comparison ignores line endings),
    "\\n" on the way out (this code decides the ending).
    """
    transformed_ip = []
    with open(EXTRACTED_DATA, "r", encoding="utf-8") as in_f:
        for line in in_f:
            ip = line.strip()
            if ip != EXCLUDED_IP:          # exact match, never "in"
                transformed_ip.append(ip)
    with open(TRANSFORMED_DATA, "w", encoding="utf-8") as out_f:
        for ip in transformed_ip:
            out_f.write(f"{ip}\n")


def load_data():
    """Archive transformed_data.txt into weblog.tar with a bare name inside."""
    with tarfile.open(LOADED_DATA, "w") as tar:                  # "w", never "a"
        tar.add(TRANSFORMED_DATA, arcname=os.path.basename(TRANSFORMED_DATA))


task_extract_data = PythonOperator(task_id="extract_data", python_callable=extract_data, dag=dag)
task_transform_data = PythonOperator(task_id="transform_data", python_callable=transform_data, dag=dag)
task_load_data = PythonOperator(task_id="load_data", python_callable=load_data, dag=dag)

task_extract_data >> task_transform_data >> task_load_data
