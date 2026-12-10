# Stage 5 · ETL and data pipelines

Two ways of moving data, both proven by counts that reconcile:

| Part | What it does | Result |
|---|---|---|
| [**5a · Python ETL**](5a-python-etl/) | Incremental sync of new sales from the MySQL OLTP database into the PostgreSQL warehouse | 1,650 new rows moved, contents verified with `SUM(quantity)`; a second run moves 0 |
| [**5b · Airflow**](5b-airflow/) | A daily DAG that extracts IPs from a web log, filters one, and archives the result, built with `BashOperator` and `PythonOperator` | 10,000 → 9,918 lines; both versions byte-identical; first run created by the scheduler |

Both parts are covered by tests that run on the real data: [`test_automation.py`](../tests/test_automation.py) and [`test_dags.py`](../tests/test_dags.py).
