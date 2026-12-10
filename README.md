# SoftCart Data Platform

[![CI](https://github.com/SaBuMa/softcart-data-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/SaBuMa/softcart-data-platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-OLTP-4479A1?logo=mysql&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-NoSQL-47A248?logo=mongodb&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Warehouse-4169E1?logo=postgresql&logoColor=white)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-2.9-017CEE?logo=apacheairflow&logoColor=white)
![Spark](https://img.shields.io/badge/Apache%20Spark-ML-E25A1C?logo=apachespark&logoColor=white)
![Looker Studio](https://img.shields.io/badge/Looker%20Studio-Dashboard-4285F4?logo=looker&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

**An end-to-end data platform for an e-commerce company, built in six stages: from the cash register to a sales forecast.**
Capstone project of the [IBM Data Engineering Professional Certificate](https://www.coursera.org/professional-certificates/ibm-data-engineer).

---

## The business question

> **SoftCart sells online in many countries. How does it capture every sale reliably, keep a trustworthy analytical copy of its data, see how the business is doing, and forecast what comes next?**

Each stage answers one part of that question with the tool built for it:

```mermaid
flowchart LR
    subgraph capture[Capture]
        OLTP[("MySQL<br/>OLTP sales<br/>(Stage 1)")]
        CAT[("MongoDB<br/>product catalog<br/>(Stage 2)")]
    end
    subgraph move[Move]
        ETL["Python ETL<br/>incremental sync<br/>(Stage 5a)"]
        DAG["Airflow DAG<br/>web-log pipeline<br/>(Stage 5b)"]
    end
    subgraph analyze[Analyze]
        DW[("PostgreSQL<br/>star-schema warehouse<br/>(Stage 3)")]
        DASH["Looker Studio<br/>dashboard<br/>(Stage 4)"]
        SPARK["Spark + Spark ML<br/>search terms & forecast<br/>(Stage 6)"]
    end
    OLTP --> ETL --> DW --> DASH
    LOG[/"web server log"/] --> DAG --> TAR[/"weblog.tar"/]
    SEARCH[/"search terms"/] --> SPARK
    MODEL[/"pre-trained model"/] --> SPARK
```

Think of it as a shop: **MySQL is the cash register** (many small, fast writes), **the warehouse is the accountant's office** (few writers, large analytical reads), **the ETL is the accountant's daily visit** (copy only the receipts filed since yesterday), and **Spark is the analyst** looking for patterns and trends.

> Each stage was built in its own lab environment with the dataset provided for it, following the course scenario. The diagram shows how the pieces fit together in the SoftCart design.

## By the numbers

| | Result | Verified by |
|---|---|---|
| **OLTP sales loaded** | 2,605 rows, backup proven by a restore round trip | `COUNT(*)` · `grep` · restore |
| **Catalog documents** | 438 in MongoDB; an index cut a TV lookup from 438 to 25 documents read | `grep` predictions · `explain()` |
| **Warehouse facts** | 300,000 sales totalling 1,201,006,258; OLAP queries at 342 / 172 / 228 rows | `awk` on the CSV · this repo's validation |
| **Dashboard** | 68,003 sales = 23,323,669, reconciled across 3 charts | Sheets pivots · this repo's validation |
| **Incremental sync** | exactly 1,650 new rows moved; a second run moves 0 | counts + `SUM(quantity)` in both databases |
| **Airflow pipeline** | 10,000 log lines → 9,918 IPs, byte-identical in Bash and Python | `wc -c` · tests |
| **Search analytics** | 10,000 searches, top 5 terms, `gaming laptop` = 499 | Spark = `grep` = shell pipeline |
| **Sales forecast for 2023** | **175.17** (Spark ML linear regression) | hand calculation of the regression line |
| **Findings** | 6 data and process issues found and documented | [data-quality-findings.md](docs/data-quality-findings.md) |
| **Automated checks** | 83 validation checks + 29 tests on every push | [GitHub Actions](.github/workflows/ci.yml) |

## The six stages

| Stage | What it builds | Tools | Key result |
|---|---|---|---|
| [1 · OLTP database](stage1-oltp-mysql/) | Sales table, index, verified backup script | MySQL, Bash | 2,605 rows; index range scan reads ~207 rows instead of 2,605 |
| [2 · NoSQL catalog](stage2-nosql-mongodb/) | Product catalog with index, queries and export | MongoDB, Bash | 389 laptops; index saves 94% of reads on televisions |
| [3 · Data warehouse](stage3-data-warehouse/) | Star schema design, loading, `GROUPING SETS` / `ROLLUP` / `CUBE`, materialized view | PostgreSQL, pgAdmin | 2 data bugs found in the provided date dimension |
| [4 · Dashboard](stage4-dashboard-looker/) | Monthly, category and quarterly sales charts | Looker Studio, Google Sheets | February's dip traced to 2 missing days |
| [5 · ETL & pipelines](stage5-etl-pipelines/) | Incremental OLTP → warehouse sync; daily Airflow DAG, built two ways | Python, MySQL, PostgreSQL, Airflow | 1,650 rows synced; Bash and Python DAGs byte-identical |
| [6 · Spark ML](stage6-spark-ml/) | Search-term analytics and a sales forecast from a saved model | PySpark, Spark ML | 2023 forecast: 175.17 |

## How every number was verified

Every stage followed the same three steps:

```
1. Predict   →  inspect the raw file first (head, wc -l, od -c, grep) and write down the expected answer
2. Produce   →  run the real tool (SQL, MongoDB, Looker, Airflow, Spark)
3. Witness   →  confirm with an independent method (awk, Python, a pivot, a restore, a hand calculation)
```

That habit caught things a "it ran without errors" approach would have missed: `wc -l` miscounting files without a final newline, a CSV parser silently dropping a log line, a test run blocking the scheduler, and a rounded coefficient shifting the forecast. The same idea runs in CI:

- **[`validation/validate.py`](validation/validate.py)**: plain Python (no Spark, no databases) that recomputes 83 numbers quoted in this repo straight from the raw files: 69 from the committed data, 14 from the Stage 1–2 sources it downloads from IBM.
- **[`tests/`](tests/)**: 29 tests. They **execute both Airflow DAGs for real** (using a small Airflow stand-in) and prove their outputs byte-identical, run the incremental sync against the real data, and load the saved Spark ML model to reproduce the 2023 forecast.

More in [docs/validation-and-ci.md](docs/validation-and-ci.md).

## What the data taught me

| Finding | Stage | Impact |
|---|---|---|
| `DimDate.csv`: 264 dates with month and day swapped, 12 quarter-end days in the wrong quarter | 3 | Would corrupt any report by date or quarter |
| February's sales dip is 2 missing days (Feb 1–2), not a slow month; January is the real outlier per day | 4 | Changes the story the chart tells |
| Synced rows get `price = 0` and the load time as their timestamp | 5a | A revenue report would count 1,650 free sales |
| A truncated log line (unclosed quote) makes a CSV reader silently drop the next line | 5b | 9,999 instead of 10,000, with no error |
| A recorded test run took the scheduler's slot for that date | 5b | No scheduled run after unpausing |
| A coefficient displayed with 4 decimals shifts the forecast by 0.065 when multiplied by 2023 | 6 | Display rounding is not data |

Details, evidence and fixes: [docs/data-quality-findings.md](docs/data-quality-findings.md). The errors I hit and how I solved them: [docs/lessons-learned.md](docs/lessons-learned.md).

## Repository structure

```
softcart-data-platform/
├── stage1-oltp-mysql/          SQL (table, load, index) + datadump.sh with a restore check
├── stage2-nosql-mongodb/       import, queries (index + explain), export
├── stage3-data-warehouse/
│   ├── 3a-design/              star schema DDL + ERD
│   └── 3b-loading-olap/        loading, GROUPING SETS, ROLLUP, CUBE, materialized view, quality checks
├── stage4-dashboard-looker/    data source design, chart specs, reconciliation, screenshots
├── stage5-etl-pipelines/
│   ├── 5a-python-etl/          automation.py (incremental sync) + connection tests
│   └── 5b-airflow/dags/        process_web_log.py (BashOperator) + process_web_log_python.py
├── stage6-spark-ml/            notebook + search_analytics.py (one function per task)
├── data/                       the source files for Stages 3–6 (2.4 MB or less each; FactSales gzipped)
├── validation/validate.py      independent recomputation of every quoted number
├── tests/                      pytest suite (DAGs, sync, parsers, Spark)
├── docs/                       findings, lessons learned, concepts, improvements, validation/CI
└── .github/workflows/ci.yml    validation + tests + Spark job on every push
```

## Run the checks yourself

```bash
pip install -r requirements-dev.txt
python validation/validate.py          # 83 checks online (69 offline: Stage 1-2 sources are downloaded)
python -m pytest -v                    # DAGs, incremental sync, parsers

pip install -r requirements-spark.txt  # needs Java 17
python -m pytest -v tests/test_stage6_spark.py
```

Each stage folder has its own README with the tasks, the code, the results and the screenshots.

## Tech stack

**Databases:** MySQL · MongoDB · PostgreSQL &nbsp;|&nbsp; **Pipelines:** Python · Bash · Apache Airflow &nbsp;|&nbsp; **Analytics:** Apache Spark · Spark ML · Looker Studio · SQL (`GROUPING SETS`, `ROLLUP`, `CUBE`, materialized views) &nbsp;|&nbsp; **Quality:** pytest · GitHub Actions

## Further reading

- [Concepts explained with analogies](docs/concepts.md): OLTP vs warehouse, star schemas, OLAP grouping, materialized views, incremental loads, DAGs, lazy evaluation
- [Improvements for production](docs/improvements.md): what a real deployment would change, stage by stage

## Author

**Santiago Burgos**, Electronics Engineer moving into data engineering.

[![GitHub](https://img.shields.io/badge/GitHub-SaBuMa-181717?logo=github)](https://github.com/SaBuMa)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-santiagoburgosm-0A66C2?logo=linkedin)](https://www.linkedin.com/in/santiagoburgosm)

## License

[MIT](LICENSE). The datasets and the pre-trained model are provided by IBM Skills Network for the course.
