# Improvements for production

The course versions are correct for grading. These are the changes a production deployment would need, stage by stage.

## Stage 1 · OLTP (MySQL)

| Improvement | Why |
|---|---|
| `sale_id BIGINT AUTO_INCREMENT PRIMARY KEY` | Every sale gets an identity; `timestamp` is unique only by luck today |
| Load into a staging table, then `INSERT ... SELECT` new rows (or a unique key with `INSERT IGNORE`) | A second load no longer doubles the table silently |
| `NOT NULL` everywhere, `CHECK (quantity > 0)`, `CHECK (price >= 0)` | Bad rows rejected at write time |
| `mysqldump --single-transaction`, date-stamped compressed dumps, retention, scheduled | Consistent backups without locking the shop |
| The restore round trip inside the backup script, failing loudly on a mismatch | A backup is only proven by a restore |
| A dedicated backup user, `local_infile` off after loading | Least privilege |

## Stage 2 · NoSQL (MongoDB)

| Improvement | Why |
|---|---|
| Rename `screen size` → `screen_size` at ingestion; store units as numbers (`ram_gb`) | No quoting; sortable values |
| A real unique key (SKU) for incremental `--mode upsert` loads | `--drop` reloads do not scale |
| A `$jsonSchema` validator | Bad documents rejected at write time |
| Compound indexes for real query shapes, checked with `explain()` | Low-selectivity indexes cost writes for little gain |

## Stage 3 · Data warehouse (PostgreSQL)

| Improvement | Why |
|---|---|
| "Unknown" rows (id −1) in every dimension | Facts with missing values still load and still count |
| `GENERATED ALWAYS AS IDENTITY` surrogate keys | The database assigns keys; the ETL cannot collide them |
| A date dimension generated from `generate_series` | Both DimDate bugs become impossible |
| `VARCHAR`/`TEXT` instead of `character(50)`; unquoted lowercase names | No hidden padding; no quoting in every query |
| `NOT NULL` + `REFERENCES` on fact keys; indexes on them | Integrity at load time; faster joins |
| `GROUPING(col)` to label subtotal rows | A subtotal `NULL` cannot be confused with a missing value |
| Unique index + `REFRESH MATERIALIZED VIEW CONCURRENTLY` after each load | Readers are not blocked; the photo never falls behind |

## Stage 4 · Dashboard (Looker Studio)

| Improvement | Why |
|---|---|
| A real date field: `DATE(year, month, day)` | Day, week, month and quarter views for free |
| Day-count checks per month; sales per day next to monthly totals | A data gap cannot pass for a slump |
| A bar chart (or a table) instead of a pie with one slice at 96% | The 2.6% and 1.2% slices become readable |
| Data labels, not hover only | PDFs, prints and phones have no tooltip |
| Connect to the warehouse instead of uploading a CSV | The dashboard refreshes with each load |

## Stage 5a · Incremental sync (Python)

| Improvement | Why |
|---|---|
| Bring `price` and the sale timestamp from the source | Synced rows otherwise look like free sales at load time |
| `INSERT ... ON CONFLICT (rowid) DO NOTHING` | A rerun after a partial failure skips existing rows |
| `psycopg2.extras.execute_values` or `COPY`; fetch in chunks | Speed and bounded memory for large backlogs |
| Change data capture (binlog) or an `updated_at` column | `rowid >` only sees new rows, never updates or deletes |
| Scripted reconciliation after each run (counts, `MAX(rowid)`, `SUM(quantity)`) | The proof runs every time |

## Stage 5b · Airflow

| Improvement | Why |
|---|---|
| `with DAG(...) as dag:` | Tasks attach automatically; no forgotten `dag=dag` |
| `grep ... \|\| [ $? -eq 1 ]` | Accepts "no lines left" as valid but still fails on a real error |
| Date-stamped outputs (`weblog_{{ ds }}.tar`) | Each daily run keeps its own archive |
| A first task that downloads the day's log; a last task that asserts the counts | Fresh input; bad runs fail loudly |
| A dedicated output folder owned by the Airflow user | `o+w` lets every user write |
| SMTP or a Slack callback | Without it the `email` argument does nothing |

## Stage 6 · Spark ML

| Improvement | Why |
|---|---|
| An explicit schema instead of `inferSchema` | Saves a full pass over the data |
| `spark.sql.shuffle.partitions` sized to the data | 200 shuffle tasks for 10 groups is overhead |
| `lower(trim(searchterm))` before counting | Variants cannot split counts |
| Save a `PipelineModel` (assembler + regression) | Callers pass a `year`; the feature step travels with the model |
| Document the training years, the unit of `sales` and the metrics with the model | A forecast needs its range and unit to mean anything |
| Re-save models when upgrading Spark | A 2.4 model may not load in later versions |
