# Lessons learned: the errors I hit and how I solved them

A log of real problems from building this project, with the diagnosis that solved each one. The pattern behind most of them: **an empty value, a wrong assumption about the environment, or a silent default**.

## Environment

| Symptom | Diagnosis | Fix |
|---|---|---|
| `No module named 'airflow'` when running the DAG with `python3` | Two Pythons: the terminal's `/usr/bin/python3` vs Airflow's `#!/usr/bin/python3.11` (`head -1 $(which airflow)`) | Test with Airflow itself: `airflow dags list-import-errors` |
| `PermissionError: [Errno 13]` writing `extracted_data.txt` | The traceback ran from `/home/airflow/...`: tasks run as another user (uid 100999), who could read but not write the folder (`drwxr-sr-x`) | `chmod o+w` on the folder; the new files then showed owner `100999` |
| `chmod u+w` changed nothing | `u` is the owner (already `rwx`); the worker is in the **others** box | Read the permission string box by box: `u` · `g` · `o` |
| `cp ... $AIRFLOW_HOME/dags` would have copied to `/dags` | `$AIRFLOW_HOME` was empty; an empty variable expands to nothing | Full paths, or the guard `"${AIRFLOW_HOME:?is not set}/dags/"` |
| `spark.version` said 2.4.3 after `pip install pyspark` | `findspark.init()` put the lab's pre-installed Spark first (`pyspark.__file__`) | Check which installation was imported, not just which was installed |
| `connection refused` from `mongoimport` | No `--host`: the tool tried `localhost`, where nothing listened | Find the real address with `db.getMongo()` |

## Data and counting

| Symptom | Diagnosis | Fix |
|---|---|---|
| `wc -l` = 2,604 for 2,605 rows | `wc -l` counts newline characters; the last line had none | Count rows, not newlines (`grep -c '^('` for a multi-row dump) |
| `grep -c INSERT` = 1 for a dump of 2,605 rows | `mysqldump` packs many rows into one extended `INSERT` | `grep -o "),(" \| wc -l` + 1 |
| Predicted 1,547 new rows, got 1,650 | Subtracted a rowid (12289) from a count (13836) | Compare like with like: rowids with rowids, counts with counts |
| Looker table had 44,838 rows, not 68,003 | A table with only dimensions is a `SELECT DISTINCT` | `Record Count` metric; its grand total (68,003) proves completeness |
| `UNIQUE(A2:G)` returned 44,839 | The open-ended range counted the empty rows below the data as one more "row" | Close the range at the last data row |
| pandas returned 9,999 log rows | An unclosed quote on line 8899 swallowed line 8900 | Parse logs as lines (`split(maxsplit=1)[0]`) |

## Code

| Symptom | Diagnosis | Fix |
|---|---|---|
| `extract_data` produced a 3-line file | `readline()` inside `for line in f` skipped every other line; the list was reassigned, not appended; `[0]` was missing | Use the loop variable, `.append()`, and `split(maxsplit=1)[0]` |
| The filter removed nothing (would have) | `"198.46.149.143\n" != "198.46.149.143"` is always true | `.strip()` on the way in, `\n` on the way out |
| `ORDER BY ... LIMIT 1` for the last rowid | Returns **no row** on an empty table: `None[0]` crashes | `COALESCE(MAX(rowid), 0)`: `MAX` always returns one row |
| `execute(sql), (rowid,)` failed | The parameter tuple sat outside the call | `execute(sql, (rowid,))` |
| `execute(sql, (1,))` failed | A parameter passed to a query with no `%s` | Pass parameters only where placeholders exist |
| `fetchall()` after an `INSERT` failed | An INSERT returns no rows | Remove it |
| `PipelineModel.load` failed: "found class name ... LinearRegressionModel" | The saved model's metadata names its class | Read the label first: `LinearRegressionModel.load` |
| `VectorAssembler(inputCols=df.columns)` | Assembled the search-terms DataFrame (4 columns, one text) for a 1-feature model | `inputCols=["year"]` on a one-row DataFrame |

## Databases

| Symptom | Diagnosis | Fix |
|---|---|---|
| `relation "dimdate" does not exist` | The table was created quoted (`"DimDate"`); unquoted names fold to lowercase | Quote it in every query, or create unquoted lowercase names |
| 8 foreign keys instead of 4 | The ERD tool's script ran twice; `ADD FOREIGN KEY` has no `IF NOT EXISTS` | Drop the `_fkey1` duplicates; re-check with `pg_constraint` |
| `COPY ... FROM '/home/project/...'` failed | Server-side `COPY` reads the **server's** disk | Client-side `\copy` (what pgAdmin's Import runs) |
| Materialized view rows came back in a different order after `REFRESH` | The view has no `ORDER BY`; a rebuild can store rows differently | Always sort when reading it |
| A demo script added rows 4, 5, 6 on a rerun | `AUTO_INCREMENT` with no natural key cannot reject duplicates | Connection tests that only read: `SELECT COUNT(*), MAX(rowid)` |

## Airflow

| Symptom | Diagnosis | Fix |
|---|---|---|
| No scheduled run after unpausing | A recorded `dags test` run held the logical date the scheduler needed | `tasks test` for single tasks; let the scheduled run be the end-to-end test |
| `next-execution` jumped ahead after manual triggers | Manual runs carry logical dates at the trigger time | Read the scheduler's plan in the UI's "Next Run" |
| A run took "30 hours" | `dags test` records its start at the logical date | Read real durations from task logs |
| Course quiz asked for the Unix command of a Python task | The reference solution used `BashOperator` | Built both versions; proved them byte-identical (`cut -d" " -f1` = `split(maxsplit=1)[0]`) |
