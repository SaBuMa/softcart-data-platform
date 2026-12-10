# Stage 5b · Daily web-log pipeline in Apache Airflow

The DAG `process_web_log` extracts the IP address from every line of a web server log, removes one IP, and archives the result, once a day. **It was built twice**, with `BashOperator` (the graded version, [`dags/process_web_log.py`](dags/process_web_log.py)) and with `PythonOperator` ([`dags/process_web_log_python.py`](dags/process_web_log_python.py)), and both produce byte-identical files.

```
accesslog.txt ──► extract_data ──► extracted_data.txt ──► transform_data ──► transformed_data.txt ──► load_data ──► weblog.tar
10,000 lines      first field      10,000 IPs              drop 198.46.149.143  9,918 IPs                tar            1 member
```

| Check | Result |
|---|---|
| Airflow | 2.9.1 |
| [`accesslog.txt`](../../data/stage5/accesslog.txt) | 10,000 lines, 1,753 distinct IPs |
| Occurrences of `198.46.149.143` | 82 |
| `extracted_data.txt` | 10,000 lines, 139,874 bytes |
| `transformed_data.txt` | 9,918 lines, 138,644 bytes = 139,874 − 82 × 15 |
| `weblog.tar` | 1 member (`transformed_data.txt`), 9,918 lines, 143,360 bytes |
| `airflow dags show` | 2 edges: extract → transform → load |
| First run after unpausing | `scheduled__2026-12-08`, success, about 10 seconds |

## The two versions

| Task | BashOperator | PythonOperator |
|---|---|---|
| 3 · extract | `cut -d" " -f1 accesslog.txt > extracted_data.txt` | `line.split(maxsplit=1)[0]` per line |
| 4 · transform | `grep -Fxv '198.46.149.143' extracted > transformed` | `ip.strip() != EXCLUDED_IP` |
| 5 · load | `tar -cvf weblog.tar -C <folder> transformed_data.txt` | `tarfile.open("w").add(..., arcname=...)` |
| Lab file size | 1,629 bytes | 3,388 bytes |

Everything else is shared: `default_args` (owner, fixed `start_date`, email, retries), a daily `schedule`, `catchup=False`, and `extract >> transform >> load`. The Python version has its own DAG id (`process_web_log_python`), because DAG ids must be unique across the dags folder; it starts paused, so it only runs when someone unpauses or triggers it.

## Results (Bash version)

| Extract | Transform | Load |
|---|---|---|
| ![extract](screenshots/bash/task3-extract-check.png) | ![transform](screenshots/bash/task4-transform-check.png) | ![tar](screenshots/bash/task5-tar-check.png) |

**The scheduler created the first run itself** (`scheduled__2026-12-08`), and the Grid view shows every run green:

![Scheduled run](screenshots/bash/task8-scheduled-run.png)

![Grid view](screenshots/bash/task9-grid-view.png)

The `load_data` log shows the `tar -v` output and **"Command exited with return code 0"**, which is what turns a BashOperator task green:

![load_data log](screenshots/bash/task9-load-data-log.png)

## Heads-ups

**Environment**
- **Two Pythons:** `python3 process_web_log.py` failed with `No module named 'airflow'`; the terminal's Python is not Airflow's (`head -1 $(which airflow)` → `python3.11`). The right test is `airflow dags list-import-errors`.
- **Two users:** tasks run as Airflow's worker (uid 100999), which could read the folder but not write it. `chmod o+w` fixed it; the outputs then showed owner `100999`.
- **`$AIRFLOW_HOME` was empty:** `cp file $AIRFLOW_HOME/dags` would have copied to `/dags`. Airflow states its folder itself: `airflow config get-value core dags_folder`.
- **A BashOperator runs each command inside `/tmp`:** relative paths would vanish, so every path is absolute.

**DAG definition**
- **A fixed `start_date`, not `days_ago(0)`:** a moving start date can keep the first run slipping a day ahead; `days_ago` is removed in Airflow 3.0.
- **`schedule`, not the deprecated `schedule_interval`; `catchup=False` stated explicitly.**
- **A run is named after the period it covers:** the interval Dec 8 → Dec 9 is logical date Dec 8 and runs when it ends, at Dec 9 00:00 UTC.

**Tasks**
- **The IP is the first field, not a fixed width:** IPs run from 7 to 15 characters.
- **pandas lost a line:** line 8899's unclosed quote swallowed line 8900 (9,999 rows). Splitting lines keeps all 10,000.
- **`grep -F -x`:** dots are dots and the whole line must match; `"198.46.149.14" in ip` would also catch `198.46.149.143`.
- **`grep` exits 1 when nothing is left:** the task then fails loudly before an empty archive is built.
- **`>`, `'w'` and `tar -c` rewrite; `>>`, `'a'` and `tar -r` would grow on every run.**

**Testing**
- **`airflow dags test` records a run; `airflow tasks test` does not.** The Python version's test run took the Dec 7 slot, and no scheduled run appeared after unpausing; the Bash version kept the slot free.

## Tested without Airflow

[`tests/test_dags.py`](../../tests/test_dags.py) imports both files with a small Airflow stand-in, checks their structure, then **runs the real Bash commands and Python callables** on the log: outputs byte-identical, reruns idempotent, `grep`'s exit code checked.

More screenshots: [`screenshots/bash/`](screenshots/bash/) and [`screenshots/python/`](screenshots/python/).
