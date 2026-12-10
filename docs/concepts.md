# Concepts, explained with analogies

The ideas behind each stage, the way they clicked while building the project.

## OLTP vs data warehouse (Stages 1 and 3)

**OLTP is the cash register; the warehouse is the accountant's office.**

```
OLTP (MySQL)                         Warehouse (PostgreSQL)
many small, fast writes              few writers, large analytical reads
one row per sale, as it happens      facts and dimensions, shaped for questions
"record this sale now"               "total sales per country per quarter"
```

## Star schema (Stage 3a)

Every sale is a **receipt** in the middle; labelled **drawers** around it describe when, what, which category and where. The design starts from the questions, not the tables: every word after "per" in a report names a dimension, and "total sales" names the measure.

```
softcartDimDate ──┐                 ┌── softcartDimItem
                  1                 1
                  n                 n
            softcartFactSales (orderid, 4 keys, price)
                  n                 n
                  1                 1
softcartDimCategory ┘               └── softcartDimCountry
```

`NOT NULL` + `REFERENCES` together: the address cannot be blank, and it must exist.

## OLAP grouping (Stage 3b)

| Operator | Analogy | Rows here |
|---|---|---|
| `GROUPING SETS` | A custom menu of totals: you list exactly which groupings you want | 56×5 + 56 + 5 + 1 = 342 |
| `ROLLUP` | A ladder: each rung drops the rightmost column | 3×56 + 3 + 1 = 172 |
| `CUBE` | A pivot table with every margin: every combination | 172 + 56 = 228 |

**An average of averages is not the average.** A subtotal's average comes from the raw orders, because groups have different sizes:

```
Class A: 30 students, average 90     Average of averages:  (90 + 50) / 2 = 70             ✗
Class B: 10 students, average 50     Real average:         (30×90 + 10×50) / 40 = 80     ✓
```

## Materialized views (Stage 3b)

**A view is a window: every look shows live data. A materialized view is a photograph of that window**: fast to look at, frozen until you take a new one (`REFRESH`).

## Indexes (Stages 1 and 2)

The index at the back of a book. It pays off when it narrows the search: the 3 pages about "Cassandra", not every page containing "the". Televisions are 6% of the catalog, so the index cuts the work by 94%; laptops are 89%, so it barely helps. Every index also costs a write.

## A Looker chart is a query (Stage 4)

```
Dimension  = GROUP BY      (what you split by)
Metric     = SUM(...)      (what you measure)
Filter     = WHERE
Sort       = ORDER BY      (without one, the tool picks)
```

## Incremental load (Stage 5a)

**The accountant's daily visit.** He doesn't recopy the whole receipt roll; he checks the number on the last receipt he filed and asks only for the receipts after it.

```
get_last_rowid()  →  12289  →  get_latest_records(12289)  →  1,650 rows  →  insert_records()
```

A second visit the same day finds nothing new: that is idempotency.

## Airflow (Stage 5b)

| Idea | Analogy |
|---|---|
| `default_args` | The standard work contract every task (worker) inherits |
| The DAG | The job posting: name, purpose, how often the shift runs |
| `>>` | An assembly line: a station starts only when the previous one passes the part along |
| Submitting a DAG | Putting the paper in the right inbox; the scheduler checks it on its own |
| Unpausing | Flipping the shift switch on |
| Logical date | A payslip for the week of Dec 1–7 is paid on Dec 8 but labelled "week of Dec 1": a run is named after the period it covers |
| f-string vs Jinja in `bash_command` | A form filled in before mailing vs blanks the post office fills on delivery day |

## File permissions (Stage 5b)

The folder is **your desk** (user `theia`); Airflow's worker is **another employee** (uid 100999) who may read papers on it but not put new ones there.

```
d  rwx  r-s  r-x
    u    g    o      ← the worker is in "o": it needs w on the FOLDER to create files
```

## Spark (Stage 6)

| Idea | Analogy |
|---|---|
| `SparkSession` | The pass at the factory's front gate: every read, query and model load goes through it |
| Lazy evaluation | `select(...).distinct()` writes a plan; nothing runs until an action (`show`, `count`) |
| Partitions | A 228 KB file fits in one 128 MB piece: one reader, reading top to bottom |
| A saved model | A sealed box: open it, read the label (metadata), then use the loader the label names |
| Linear regression with one feature | A ruler laid across past years: give it a year, it reads the ruler's height there |

## Rounding

**Rounding is a display choice until you compute with the rounded value.** Then it is a data choice, and the lost decimals are gone for good. Store full precision; round at the last step.
