# Data quality findings

Six issues surfaced while building the platform. None of them raised an error. Each was caught by comparing a result with an independent prediction. For the course, the provided data stayed as given; every finding is documented here with its evidence and the fix a production pipeline would apply.

| # | Finding | Stage | Caught by |
|---|---|---|---|
| 1 | Swapped dates and wrong quarters in `DimDate.csv` | 3 | Recomputing each stored value from its parts |
| 2 | February's dip is missing data, not a slow month | 4 | Counting the days present per month |
| 3 | Synced rows carry `price = 0` and a load-time timestamp | 5a | Spot-checking one row in both databases |
| 4 | A truncated log line makes a CSV reader drop the next line | 5b | Predicting 10,000 lines, getting 9,999 |
| 5 | A recorded test run blocked the first scheduled run | 5b | Reading the run ids (`manual__` vs `scheduled__`) |
| 6 | A rounded display shifted a hand-checked forecast | 6 | Comparing the model with the regression line by hand |

---

## 1 · Stage 3: two bugs in the provided date dimension

**Swapped dates (264 rows).** The `date` column disagrees with its own `year`, `month` and `day` columns:

```sql
SELECT COUNT(*) FROM "DimDate" WHERE date <> MAKE_DATE(year, month, day);   -- 264
```

`dateid 367` should be 2020-01-02 (2019 has 365 days), and its parts say so, but `date` says 2020-02-01. A DD-MM string was read as MM-DD upstream. The count reconciles exactly:

```
pairs where both day ≤ 12 and month ≤ 12:   12 × 12 = 144 per year
minus the dates that swap into themselves:   −12   (01-01, 02-02 … 12-12)
dates that change:                           132 per year × 2 affected years (2020, 2021) = 264
```

**Wrong quarters (12 rows).** The last day of every quarter carries the next quarter's number (March 31 → Q2 … December 31 → Q1): 4 days × 3 years = 12 rows. It's an off-by-one at a boundary. A "30-day months" theory was tested and rejected, because it cannot explain December 31 → Q1.

**Impact:** neither affects the graded queries (which use `year`, never `date` or `quarter`), but any report by date or quarter would be wrong.
**Fix:** generate the date dimension from one value (`generate_series`) and derive every column from it, so these bugs become impossible; run both checks after every load.

## 2 · Stage 4: February's dip is two missing days

The monthly line chart shows February as the weakest month (1,673,807). Counting the days present:

```
February 2020 has 29 days (leap year); the file has days 3 to 29: 27 days
Feb 1 and 2 were a Saturday and a Sunday, but every other weekend of the year has sales
```

Per day, February is ordinary, and January is the real outlier:

| Month | Days in file | Sales per day |
|---|---|---|
| January | 31 | **69,148** |
| February | 27 | 61,993 |
| April | 30 | 62,229 |
| December | 31 | 62,153 |

**Impact:** the chart tells a "slow February" story that the data does not support.
**Fix:** check day counts per month after every load, and show sales per day next to monthly totals.

## 3 · Stage 5a: synced rows look like free sales

The OLTP table has no `price` or `timestamp`, so every row the sync copies takes the warehouse's DEFAULTs:

```
MySQL record:   (12290, 6715, 80213, 1)
Warehouse row:  (12290, 6715, 80213, 0.0, 1, 2026-12-05 08:59:56)   price ← DEFAULT · time ← load
```

The load time is also stored as UTC with no zone attached: the load ran at about 03:59 in Bogotá (UTC−5) and was stored as 08:59.

**Impact:** a revenue report would count 1,650 sales at price 0, dated by the load instead of the sale.
**Fix:** bring price and sale time from the source (or a price table); use `timestamp with time zone`.

## 4 · Stage 5b: a truncated log line hides the next one

Line 8899 of `accesslog.txt` ends inside an unclosed quote:

```
line 8899:  46.118.127.106 ... "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html⏎
line 8900:  180.76.5.152 - - [20/May/2015...    ← a CSV reader thinks this is still inside the quote
```

`pandas.read_csv(sep=r"\s+")` returned **9,999 rows**, with line 8900 merged into line 8899 and no warning. Splitting each line at its first space (`split(maxsplit=1)[0]`, or `cut -d" " -f1`) keeps all 10,000. A test in this repo reproduces the loss with Python's `csv` module.

**Impact:** one IP silently missing from every downstream file.
**Fix:** parse logs as lines, not as CSV; count and report malformed lines.

## 5 · Stage 5b: a test run took the scheduler's slot

`airflow dags test process_web_log 2026-12-07` **records** a run for logical date Dec 7. When the DAG was unpaused, the interval that had just ended was exactly Dec 7, so the scheduler did not create a run for it: the slot was taken by the test (`manual__2026-12-07`). The next scheduled run would only come at the end of the following day.

The Bash version avoided it: single tasks were tested with `airflow tasks test` (a temporary run, not recorded), and the first scheduled run (`scheduled__2026-12-08`) served as the end-to-end test.

**Fix:** test with `tasks test`, or with `dags test` on a logical date the schedule will never use.

## 6 · Stage 6: a rounded display shifted the forecast

The hand check of the 2023 forecast disagreed with the model by 0.065:

```
displayed coefficient   6.5226        × 2023 − 13019.989... = 175.2307
real coefficient        6.52256786... × 2023 − 13019.989... = 175.1656  = the model
gap                     0.0000321 × 2023 ≈ 0.065
```

`DenseVector` rounds what it **displays** to 4 decimals. Multiplying by a large input (2023) magnified a 5th-decimal difference into the 2nd decimal.

**Fix:** compute with `model.coefficients[0]` (full precision), and round only for display.

---

## Smaller format traps, found by inspecting files before loading

| File | Trap | Consequence if missed |
|---|---|---|
| `oltpdata.csv` | No header row; no final newline (`wc -l` says 2,604 for 2,605 rows) | A "header" option drops the first sale |
| `catalog.json` | No final newline (437 for 438 documents); a field name with a space (`screen size`) | Off-by-one prediction; unquoted field is a JavaScript syntax error |
| `DimCountry.csv` | Starts with a UTF-8 BOM | Breaks tools that match columns by header name |
| `sales.csv` | Windows line endings (`\r\n`); a leading space in every timestamp | A strict parser rejects the timestamps |
| `accesslog.txt` | IPs from 7 to 15 characters | Cutting by character position chops IPs |
| `searchterms.csv` | BOM **and** no final newline: `wc -l` is right by coincidence | The first column could be named `﻿day` |
