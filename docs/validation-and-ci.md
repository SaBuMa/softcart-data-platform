# Validation and CI

**The idea:** a number is only trustworthy when two independent methods agree. During the project that meant predicting every count from the raw file before the real tool produced it. This repo automates the same habit.

```
raw files ──► validation/validate.py (plain Python)  ──┐
                                                        ├──► must agree with the numbers in every README
raw files ──► tests/ (the project's own code)        ──┘
```

## 1 · `validation/validate.py`: the independent witness

Plain Python, no Spark, no databases, no Airflow. It recomputes **83 numbers** quoted in this repo:

| Stage | Source | What it recomputes |
|---|---|---|
| 1 | `oltpdata.csv` (downloaded) | 2,605 rows, `wc -l` = 2,604, no header, 87 repeated customers |
| 2 | `catalog.json` (downloaded) | 438 documents, 389 / 24 / 25 by type, 8 six-inch phones, average screen 6 |
| 3 | `data/stage3/` (FactSales gzipped) | 1,096 / 5 / 56 / 300,000 rows, 1,201,006,258, 0 orphan keys, yearly totals and averages, 342 / 172 / 228 OLAP rows, 56 countries in the view, 264 swapped dates, 12 wrong quarters |
| 4 | `data/stage4/ecommerce.csv` | 68,003 rows, 23,323,669 total, 44,838 distinct rows, monthly / category / quarterly sales, Feb 1–2 missing |
| 5a | `data/stage5/sales.sql`, `sales.csv` | 13,836 vs 12,186 rows, 1,650 new, `SUM(quantity)` 4,955, shared rows identical |
| 5b | `data/stage5/accesslog.txt` | 10,000 lines, 82 excluded, 139,874 → 138,644 bytes, the truncated line 8899 |
| 6 | `data/stage6/searchterms.csv`, `model.tar.gz` | BOM, 10,000 rows, 10 terms, 499, top 5 and the 6th, the model's class and Spark version |

Offline, the Stage 1–2 downloads are skipped; in CI, `--require-network` turns a failed download into a failure.

## 2 · `tests/`: the project's code, executed

| File | Tests | What it proves |
|---|---|---|
| `test_dags.py` | 12 | Both DAG files import, define the right arguments and pipeline, and **run for real**: the Bash commands in a temp folder, the Python callables on the same input. Outputs are byte-identical; reruns are idempotent; `grep` fails loudly when nothing is left. |
| `test_automation.py` | 7 | The Stage 5a sync on the real data: 12289 → 1,650 rows → 13,836; a second run moves 0; an empty warehouse copies everything; columns land in place; duplicates are rejected. |
| `test_validation.py` | 4 | Every validation check passes; the Stage 1–2 parsers read their formats; the expected numbers agree with each other. |
| `test_stage6_spark.py` | 6 | On real Spark: schema, shape, counts, top 5, and the saved model reproduces the 2023 forecast. |

**How the DAGs run without Airflow.** `tests/airflow_stub.py` registers a small stand-in for `airflow.models.DAG` and the two operators. It records what a DAG file declares (arguments, tasks, commands, callables, `>>` links) without a scheduler or database. The DAG files read their folder from `CAPSTONE_STAGING`, so tests point them at a temporary copy of the log.

**How the sync runs without MySQL or PostgreSQL.** Two in-memory SQLite databases stand in, loaded with the real `sales.sql` and `sales.csv`. A thin wrapper translates the `%s` placeholders that `mysql.connector` and `psycopg2` use into SQLite's `?`.

## 3 · GitHub Actions

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs two jobs on every push:

| Job | Steps |
|---|---|
| **Validation + tests** | Python 3.11 → `validate.py --require-network` → `pytest` |
| **Stage 6 on Spark** | Python 3.11 + Java 17 + PySpark 3.5 → `pytest tests/test_stage6_spark.py` |

The badge at the top of the README is live: it reports the last run, so it cannot claim something that isn't true.

## Run it locally

```bash
pip install -r requirements-dev.txt
python validation/validate.py
python -m pytest -v

pip install -r requirements-spark.txt     # Java 17 required
python -m pytest -v tests/test_stage6_spark.py
```
