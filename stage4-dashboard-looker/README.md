# Stage 4 · Sales dashboard in Looker Studio

SoftCart's 2020 sales file (`ecommerce.csv`) loaded into Google Looker Studio, with a data source designed field by field and three charts: monthly sales, sales by category, and quarterly mobile phone sales. **Every chart reconciles to the file's grand total of 23,323,669**, checked in a Google Sheets pivot during the project and recomputed in this repo's validation.

**A Looker chart is a query in disguise:**

```
Dimension  = GROUP BY      (what you split by: month, category, quarter)
Metric     = SUM(...)      (what you measure: price)
Filter     = WHERE         (year = 2020, item = Mobile)
Sort       = ORDER BY      (without one, Looker picks the order)
```

| Check | Result |
|---|---|
| Data rows in [`ecommerce.csv`](../data/stage4/ecommerce.csv) | 68,003 (plus a header) |
| Grand total of `price` | 23,323,669 |
| Task 2 table | 44,838 rows; `Record Count` grand total 68,003 |
| Task 4, months | 12 points, sum 23,323,669 |
| Task 5, categories | 96.3% / 2.6% / 1.2%, sum 23,323,669 |
| Task 6, mobile phones | 4 quarters, sum 7,561,330 |
| Data quality | February 1 and 2 missing from the file |

## Tasks 1–3 · Load the data and design the data source

![CSV uploaded](screenshots/task1-csv-uploaded.png)

**Task 2, first 10 rows.** A Looker table is a `GROUP BY`, not a `SELECT *`: with only dimensions it acts like `SELECT DISTINCT`, merging the 23,165 rows that repeat exactly. `Record Count` as a metric shows how many sales each row stands for, and its grand total (68,003) proves the upload is complete. Sorted by `month` then `day`: sorting by `year` (2020 on every row) sorts nothing.

![First 10 rows with Record Count](screenshots/task2-first-10-rows.png)

**Task 3, the data source: the `CREATE TABLE` of Looker.**

| Field | Type | Default aggregation | Why |
|---|---|---|---|
| `category`, `item` | Text | None | Labels to group by |
| `day` · `month` · `quarter` | Day of month · Month · Quarter | None | Calendar parts, never added up; `month` then sorts and prints as January…December |
| `year` | Number | None | `SUM(year)` would show 2020 × 68,003 = 137,366,060 |
| `price` | Number | Sum | The one field to add up: total sales |

No currency type: the file never says which currency the prices are in.

![Data source fields](screenshots/task3-data-source-fields.png)

## Task 4 · Monthly total sales, 2020 (line chart)

```
SELECT month, SUM(price) WHERE year = 2020 GROUP BY month ORDER BY month
```

All 12 values match the Sheets pivot and the raw file. The `year = 2020` filter changes nothing today, but it makes the chart mean what its title says if 2021 rows are ever appended.

![Monthly sales line chart](screenshots/task4-line-chart-monthly-sales.png)

**February's dip is missing data.** The file has February days 3 to 29: 27 of 29. Per day, February (61,993) sits next to April and December; **January (69,148) is the real outlier**. Details: [data-quality-findings.md](../docs/data-quality-findings.md#2--stage-4-februarys-dip-is-two-missing-days).

## Task 5 · Total sales by category (pie chart)

| Category | Total sales | Share |
|---|---|---|
| Electronics | 22,456,250 | 96.3% |
| Ebooks | 594,863 | 2.6% |
| Music | 272,556 | 1.2% |
| **Total** | **23,323,669** | **100%** |

![Category pie chart](screenshots/task5-pie-chart-categories.png)

The Music slice is too thin to carry a label, so the screenshot was taken with its tooltip open. Hover does not exist in a PDF, a print or on a phone, and with one category at 96%, a bar chart would be the better chart.

## Task 6 · Quarterly mobile phone sales (bar chart)

Q1 1,905,903 · Q2 1,953,107 · Q3 1,865,315 · Q4 1,837,005 · **total 7,561,330**

![Mobile quarterly bar chart](screenshots/task6-bar-chart-mobile-quarters.png)

- **Mobile is an item, not a category.** `category = 'Mobile'` returns 0 rows (obviously wrong); `category = 'Electronics'` adds laptops and tablets, about 3× too big and easy to miss. A plausible wrong answer is worse than an empty chart.
- **A bar's length is its value, so bars start at 0.** The quarters differ by at most 6%; cut at 1.8m, Q2 would look 4 times taller than Q4.

## Witnesses

| Monthly pivot | Mobile pivot |
|---|---|
| ![Monthly pivot](screenshots/task4-monthly-pivot-witness.png) | ![Mobile pivot](screenshots/task6-mobile-pivot-witness.png) |

## What I'd improve

A real date field (`DATE(year, month, day)`), day-count checks and sales per day, a bar chart instead of the pie, data labels instead of hover, and a live connection to the warehouse instead of a CSV upload. Details: [docs/improvements.md](../docs/improvements.md#stage-4--dashboard-looker-studio).
