"""process_web_log · Stage 5b (graded version, BashOperator).

Daily pipeline: extract the IP address from every line of a web server log,
drop one IP, and archive the result.

    accesslog.txt ─► extract_data ─► transform_data ─► load_data ─► weblog.tar
    10,000 lines      cut field 1     grep -Fxv IP     tar -C       1 member, 9,918 lines

The same pipeline in Python lives in process_web_log_python.py; both produce
byte-identical extracted/transformed files (checked in tests/).
"""
from datetime import datetime, timedelta
import os

from airflow.models import DAG
from airflow.operators.bash import BashOperator

# Settings: one place for every path and value. CAPSTONE_STAGING lets tests run
# the real commands in a temporary folder; the lab uses the default.
STAGING = os.environ.get("CAPSTONE_STAGING", "/home/project/airflow/dags/capstone")
INPUT_LOG = os.path.join(STAGING, "accesslog.txt")
EXTRACTED_DATA = os.path.join(STAGING, "extracted_data.txt")
TRANSFORMED_DATA = os.path.join(STAGING, "transformed_data.txt")
LOADED_DATA = os.path.join(STAGING, "weblog.tar")
EXCLUDED_IP = "198.46.149.143"

# Task 1: DAG arguments, the standard contract every task inherits
default_args = {
    "owner": "Santiago Burgos",
    "start_date": datetime(2026, 12, 8),        # fixed, never datetime.now() or days_ago()
    "email": ["your_email@example.com"],
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

# Task 2: DAG definition
dag = DAG(
    "process_web_log",
    default_args=default_args,
    description="Daily: extract IPs from the web log, drop 198.46.149.143, archive to weblog.tar",
    schedule=timedelta(days=1),
    catchup=False,
)

# Task 3: the IP is everything before the first space (field 1)
task_extract_data = BashOperator(
    task_id="extract_data",
    bash_command=f'cut -d" " -f1 {INPUT_LOG} > {EXTRACTED_DATA}',
    dag=dag,
)

# Task 4: keep every line that is NOT exactly the excluded IP
#   -v invert · -F fixed string (dots are dots) · -x whole line
task_transform_data = BashOperator(
    task_id="transform_data",
    bash_command=f"grep -Fxv '{EXCLUDED_IP}' {EXTRACTED_DATA} > {TRANSFORMED_DATA}",
    dag=dag,
)

# Task 5: archive with a bare name inside (-C enters STAGING first, like arcname)
task_load_data = BashOperator(
    task_id="load_data",
    bash_command=f"tar -cvf {LOADED_DATA} -C {STAGING} {os.path.basename(TRANSFORMED_DATA)}",
    dag=dag,
)

# Task 6: the pipeline
task_extract_data >> task_transform_data >> task_load_data
