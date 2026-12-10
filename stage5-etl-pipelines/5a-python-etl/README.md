# Stage 5a · Incremental ETL in Python (MySQL → PostgreSQL)

**The accountant's daily visit.** [`automation.py`](automation.py) checks the last receipt filed in the warehouse, asks the cash register only for the receipts after it, and files them. It moved exactly 1,650 new rows, every result matched its prediction, and a second run moved nothing.

```
MySQL sales.sales_data (OLTP)                         PostgreSQL sales.sales_data (warehouse)
   rowid 104 ... 13939                                   rowid 104 ... 12289
        │                                                      │
        │  2. get_latest_records(12289)          1. get_last_rowid() → 12289
        │     SELECT ... WHERE rowid > 12289                   │
        └──────────── 1,650 records ──► 3. insert_records() ───┘
```

| Check | Result |
|---|---|
| MySQL rows after importing [`sales.sql`](../../data/stage5/sales.sql) | 13,836 (rowid 104 to 13939, no gaps) |
| Warehouse rows after loading [`sales.csv`](../../data/stage5/sales.csv) | 12,186 (rowid 104 to 12289) |
| Task 1, last rowid in the warehouse | 12289 |
| Task 2, new records in MySQL | 1,650 = 13939 − 12289 = 13836 − 12186 |
| Task 4, first run | 12289 · 1,650 · 1,650 |
| Warehouse after the sync | 13,836 rows, max rowid 13939 = MySQL |
| `SUM(quantity)` of the new rows | 4,955 in the warehouse = 4,955 in `sales.sql` |
| Task 4, second run | 13939 · 0 · 0 (idempotent) |

## Preparation

| Source (MySQL) | Warehouse (PostgreSQL) |
|---|---|
| `SOURCE sales.sql;` → 13,836 rows. Witnesses: `grep -c '^('` and 13939 − 104 + 1 | [`warehouse_sales_data.sql`](warehouse_sales_data.sql) + pgAdmin import → 12,186 rows |
| 4 columns: **no `price`, no `timestamp`** | `price` and `timeestamp` get DEFAULTs, because synced rows arrive without them |
| [`mysqlconnect.py`](mysqlconnect.py) → `(13836, 13939)` | [`postgresqlconnect.py`](postgresqlconnect.py) → `(12186, 12289)` |

Both connection tests **read and write nothing**: `SELECT COUNT(*), MAX(rowid)` proves host, credentials, database and table in one query. (The course's sample scripts created demo tables; the MySQL one even added duplicate rows on every rerun.)

![MySQL connection test](screenshots/prep-mysqlconnect-output.png)

## The three functions

**Task 1 · `get_last_rowid()`**: `SELECT COALESCE(MAX(rowid), 0) FROM sales_data`

```
Empty table + COALESCE(MAX(rowid), 0)  → 1 row: 0                    → copies everything ✓
Empty table + ORDER BY ... LIMIT 1     → 0 rows: fetchone() = None  → None[0] → crash ✗
If None reached the next query         → rowid > NULL is never true → 0 records, no error ✗
```

**Task 2 · `get_latest_records(rowid)`**: explicit columns, a `%s` placeholder (never an f-string), `ORDER BY rowid` so every load ends at a clean cut.

**Task 3 · `insert_records(records)`**: `executemany` with an **explicit column list** and one commit (all or nothing). Without the column list, PostgreSQL fills by position:

```
values:   (12290, 6715, 80213, 1)
columns:  rowid, product_id, customer_id, price ← 1, quantity ← NULL     (no error, 1,650 corrupted rows)
```

> The repo version receives each connection as an argument and reads credentials from environment variables ([`.env.example`](.env.example)), so the same logic runs in the tests against SQLite. The lab version opened both connections at module level.

## Task 4 · Test the synchronization

| Test | Predicted | Result |
|---|---|---|
| Warehouse before | 12,186 · max 12289 | ✓ |
| First run prints | 12289 · 1,650 · 1,650 | ✓ |
| Warehouse after = MySQL | 13,836 · max 13939 | ✓ |
| `COUNT(*), SUM(quantity) WHERE rowid > 12289` in both databases | 1,650 · same sum | 1,650 · 4,955 ✓ |
| Row 12290 in both | ids and quantity match; price 0; load time | ✓ |
| Second run | 13939 · 0 · 0 | ✓ |

![First and second run](screenshots/task4-first-and-second-run.png)

A matching `SUM(quantity)` proves `quantity` landed in the right column, which a matching count alone cannot.

| MySQL row 12290 | Warehouse row 12290 |
|---|---|
| ![MySQL](screenshots/task4-mysql-row-12290.png) | ![Warehouse](screenshots/task4-warehouse-row-12290.png) |

**Finding:** every synced row has `price = 0` and the load time as its timestamp (stored as UTC with no zone: 08:59 for a load at 03:59 in Bogotá). See [data-quality-findings.md](../../docs/data-quality-findings.md#3--stage-5a-synced-rows-look-like-free-sales).

## Run it

```bash
pip install mysql-connector-python psycopg2-binary
set -a; source .env; set +a          # MYSQL_* and PG_* variables, see .env.example
python automation.py
```

The logic is covered by [`tests/test_automation.py`](../../tests/test_automation.py) on the real data.
