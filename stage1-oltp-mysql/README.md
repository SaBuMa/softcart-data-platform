# Stage 1 · OLTP database in MySQL

**The cash register.** A `sales` database with one `sales_data` table, loaded from a CSV, indexed, and backed up with a bash script whose output was proven complete by restoring it: 2,605 rows in, 2,605 rows back.

| Check | Result |
|---|---|
| Rows in `oltpdata.csv` | 2,605 (no header row) |
| `wc -l` on the file | 2,604: the last line has no trailing newline |
| `COUNT(*)` after loading | 2,605 · null `timestamp` or `price`: 0 |
| Repeated `customer_id` values | 87, so it cannot be a primary key |
| Rows read by a filtered query with index `ts` | ~207 (range scan) instead of 2,605 |
| Rows after restoring `sales_data.sql` into a scratch database | 2,605 |

**Files:** [`sql/`](sql/) (table, load, index) · [`scripts/datadump.sh`](scripts/datadump.sh) · [`scripts/verify_restore.sh`](scripts/verify_restore.sh) · [`scripts/inspect_oltpdata.sh`](scripts/inspect_oltpdata.sh)

## Inspect before loading

```bash
head -3 oltpdata.csv                              # no header row
wc -l oltpdata.csv                                # 2604 for 2605 rows: wc counts newline characters
cut -d, -f2 oltpdata.csv | sort | uniq -d | wc -l # 87 repeated customer IDs
```

Importing with "first line is a header" would silently drop the first sale. Predicting 2,605 before loading turned the later `COUNT(*)` into a check instead of a guess.

## Task 2 · Table design

| Column | Type | Why |
|---|---|---|
| `product_id` | `INT` | Whole-number ID; repeats across sales |
| `customer_id` | `INT` | 87 values repeat: a loyalty card swiped at every purchase, not a key |
| `price` | `DECIMAL(10,2)` | Money must be exact. `DOUBLE` is binary floating point, and bare `DECIMAL` means `DECIMAL(10,0)`: `CAST(12.99 AS DECIMAL)` returns 13 |
| `quantity` | `INT` | Whole units, 1 to 5 here |
| `timestamp` | `DATETIME` | Stored as given. `TIMESTAMP` converts to UTC and only covers 1970–2038. Quoted with backticks: it is also a type name |

## Task 3 · Load and count

`LOAD DATA LOCAL INFILE` with an explicit column list ([`02_load_data.sql`](sql/02_load_data.sql)). Local file loading needs both switches: server `local_infile = 1` and client `--local-infile=1`.

- **No `IGNORE 1 LINES`:** the file has no header.
- **Re-running duplicates every row:** with no primary key, 2,605 silently becomes 5,210. `TRUNCATE` first.
- **A correct count is not correct values:** `LOAD DATA` turns unreadable values into `NULL` or `0000-00-00` with only a warning, so the null check runs too.

## Task 4 · Index `ts` on `timestamp`

| Query | Access | Rows | Meaning |
|---|---|---|---|
| `GROUP BY timestamp` over all rows | `index` | 2,605 | Walks the sorted index; never touches the table (covering index) |
| `WHERE timestamp > '2020-09-05 17:00:00'` | `range` | ~207 | Jumps to 17:00:00 and reads only from there |

`EXPLAIN` proves the index is **used**, not just that it exists.

## Task 5 · `datadump.sh`

```bash
set -euo pipefail                     # stop on any error, unset variable, or failed pipe
mysqldump sales sales_data > "$TMP"   # credentials from ~/.my.cnf (chmod 600), never the script
mv "$TMP" "$OUTPUT"                   # replace the old dump only when the new one succeeded
```

- **The shell empties the output file before `mysqldump` starts:** writing to a temp file and renaming means the file is either the complete new dump or the previous good one.
- **`-p` cancels the option file:** it means "ask me for a password", so the script would stop and wait.
- **`grep -c INSERT` returned 1:** `mysqldump` packs many rows into one extended `INSERT`. `grep -o "),(" | wc -l` gives 2,604 separators = 2,605 rows.
- **A backup is only proven by a restore:** [`verify_restore.sh`](scripts/verify_restore.sh) restores into a scratch database, counts, and fails loudly on a mismatch.

## What I'd improve

A surrogate `sale_id` primary key, `NOT NULL` + `CHECK` constraints, staging-table loads, `--single-transaction` date-stamped backups on a schedule, and a dedicated backup user. Details: [docs/improvements.md](../docs/improvements.md#stage-1--oltp-mysql).
