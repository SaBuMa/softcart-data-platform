# Stage 3 · Data warehouse in PostgreSQL

**The accountant's office.** Stage 3a designs SoftCart's star schema; Stage 3b loads a provided warehouse and answers reporting questions with `GROUPING SETS`, `ROLLUP`, `CUBE` and a materialized view. Every count was predicted before running, and every total was checked by a second, independent method.

## 3a · Star schema design

![SoftCart star schema](3a-design/softcart-star-schema.png)

**The design starts from the reports, not the tables.** Every word after "per" names a dimension; "total sales" names the measure:

| Report | Dimensions | Measure |
|---|---|---|
| Total sales per year per country | Date (year), Country | `SUM(price)` |
| Total sales per month per category | Date (month), Category | `SUM(price)` |
| Total sales per quarter per country | Date (quarter), Country | `SUM(price)` |
| Total sales per category per country | Category, Country | `SUM(price)` |

The quarterly report is what revealed the first draft's date dimension was missing a `quarter` column.

**DDL:** [`3a-design/softcart_star_schema.sql`](3a-design/softcart_star_schema.sql) · **Checks:** [`verify_schema.sql`](3a-design/verify_schema.sql)

| Check | Result |
|---|---|
| Database | `staging` |
| Tables | 5: four dimensions + one fact |
| Foreign keys on the fact table | 4 (8 after the generated script ran twice; duplicates dropped) |
| Insert with a missing `dateid` | Rejected by `softcartfactsales_dateid_fkey` |

**Design decisions**

- **`dateid INT` (YYYYMMDD) + `fulldate DATE`:** the integer key allows an "Unknown" row (−1) so no sale is lost; `fulldate` keeps date validation.
- **Number and name for each period:** the number sorts (`ORDER BY monthname` gives April, August, December…), the name displays.
- **Surrogate keys protect facts from renames;** `UNIQUE` on names stops two "Ebook" rows from splitting one category's sales.
- **`NOT NULL` + `REFERENCES` on every fact key:** a foreign key alone accepts `NULL`, and that sale would vanish from every join.
- **`DECIMAL(10,2)`, not `MONEY`:** `MONEY` formats by a server setting and holds one currency.
- **Star, not snowflake:** every dimension connects only to the fact.
- **The crow's foot goes where the foreign key lives:** the first ERD draft had it on the dimensions ("one sale has many dates").

## 3b · Loading and OLAP reporting

**Files:** [`3b-loading-olap/`](3b-loading-olap/): tables, loading, one file per query, the materialized-view experiment, data quality checks.
**Data:** [`data/stage3/`](../data/stage3/): the four CSVs as provided (`FactSales.csv.gz` is compressed: `gunzip -k FactSales.csv.gz` before loading). Every number below is recomputed from them in CI by [`validation/validate.py`](../validation/validate.py).

| Check | Result |
|---|---|
| `DimDate` · `DimCategory` · `DimCountry` rows | 1,096 · 5 · 56 |
| `FactSales` rows | 300,000 |
| `SUM(amount)` | 1,201,006,258 in SQL = in the raw file (`awk`) |
| Task 5, `GROUPING SETS` | 342 rows = 56×5 + 56 + 5 + 1 |
| Task 6, `ROLLUP` | 172 rows = 3×56 + 3 + 1 |
| Task 7, `CUBE` | 228 rows = 172 + 56 |
| Task 8, materialized view | 56 rows, `SUM(total_sales)` = 1,201,006,258 |
| Data quality bugs in `DimDate` | 264 swapped dates, 12 wrong quarters |

**Loading (Tasks 1–4).** Each file ends differently, so `wc -l` means something different for each:

| File | Ends with a newline? | `wc -l` | Rows predicted | Loaded |
|---|---|---|---|---|
| `DimDate.csv` | No | 1,096 | 1,096 | 1,096 ✓ |
| `DimCategory.csv` | No | 5 | 5 | 5 ✓ |
| `DimCountry.csv` | Yes (and starts with a BOM) | 57 | 56 | 56 ✓ |
| `FactSales.csv` | No | 300,000 | 300,000 | 300,000 ✓ |

- **Three machines, three disks:** server-side `COPY ... FROM '/home/project/...'` looks on the database server; `\copy` (what pgAdmin's Import runs) reads on the client.
- **Quoted table names keep their capitals:** `SELECT * FROM DimDate` fails with `relation "dimdate" does not exist`.
- **`COPY` is all-or-nothing;** `TRUNCATE` first makes a reload idempotent.

**Yearly subtotals (`ROLLUP`), checked against a Python recomputation from the CSVs:**

| Year | Total sales |
|---|---|
| 2019 | 399,729,036 |
| 2020 | 400,441,641 |
| 2021 | 400,835,581 |
| **Total** | **1,201,006,258** |

**Averages (`CUBE`):** 2019 3,999.69 · 2020 3,995.23 · 2021 4,015.18 · overall 4,003.35. A subtotal's average comes from the raw orders, never from an average of averages.

**The materialized view is a photograph.** [`07_photo_experiment.sql`](3b-loading-olap/07_photo_experiment.sql) inserts a fake order, shows the view still holding the old value, refreshes, shows the new one, and rolls everything back, refresh included.

- **Row order changed after `REFRESH`, the data did not:** the view has no `ORDER BY`.
- **`IF NOT EXISTS` keeps an outdated definition** when the query changes: `DROP` then `CREATE`.

## Data quality findings

[`08_data_quality_checks.sql`](3b-loading-olap/08_data_quality_checks.sql) found two bugs in the provided `DimDate.csv`, by recomputing each stored value from its parts:

- **264 dates with month and day swapped** (2020 and 2021). The count reconciles exactly: 132 swappable dates per year × 2 years.
- **12 quarter-end days in the next quarter** (March 31 → Q2 … December 31 → Q1): 4 days × 3 years.
- **`character(50)` pads every value:** `length` says 5, `octet_length` says 50, and `concat` keeps the padding while `||` strips it.

Neither bug affects the graded queries (they use `year`), but any report by date or quarter would be wrong. Full analysis: [docs/data-quality-findings.md](../docs/data-quality-findings.md#1--stage-3-two-bugs-in-the-provided-date-dimension).

## What I'd improve

"Unknown" dimension rows, identity keys, a generated date dimension, `TEXT` instead of `character(50)`, constraints and indexes on fact keys, `GROUPING()` labels for subtotal rows, and concurrent refreshes. Details: [docs/improvements.md](../docs/improvements.md#stage-3--data-warehouse-postgresql).
