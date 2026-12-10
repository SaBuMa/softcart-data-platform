"""Stage 5b: both DAG files, inspected and executed for real (no Airflow needed).

The Bash commands run in a temporary folder through CAPSTONE_STAGING; the Python
callables run on the same input. Their outputs must be byte-identical.
"""
from datetime import datetime, timedelta
import importlib.util
import os
import shutil
import subprocess
import tarfile

import pytest

import airflow_stub
from conftest import DATA, ROOT

DAGS = os.path.join(ROOT, "stage5-etl-pipelines", "5b-airflow", "dags")
LOG = os.path.join(DATA, "stage5", "accesslog.txt")


def load_dag_module(filename, staging, monkeypatch):
    airflow_stub.install()
    monkeypatch.setenv("CAPSTONE_STAGING", str(staging))
    spec = importlib.util.spec_from_file_location(filename[:-3], os.path.join(DAGS, filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def staging(tmp_path):
    folder = tmp_path / "capstone"
    folder.mkdir()
    shutil.copy(LOG, folder / "accesslog.txt")
    return folder


@pytest.fixture
def bash_dag(staging, monkeypatch):
    return load_dag_module("process_web_log.py", staging, monkeypatch)


@pytest.fixture
def python_dag(tmp_path, monkeypatch):
    folder = tmp_path / "capstone_py"
    folder.mkdir()
    shutil.copy(LOG, folder / "accesslog.txt")
    return load_dag_module("process_web_log_python.py", folder, monkeypatch)


def run_bash(module):
    for task_id in ("extract_data", "transform_data", "load_data"):
        result = subprocess.run(["bash", "-c", module.dag.tasks[task_id].bash_command],
                                capture_output=True, text=True)
        assert result.returncode == 0, (task_id, result.stderr)   # BashOperator: non-zero = failed task


def run_python(module):
    for task_id in ("extract_data", "transform_data", "load_data"):
        module.dag.tasks[task_id].python_callable()


# ----------------------------------------------------------------- structure (Tasks 1, 2, 6)
@pytest.mark.parametrize("filename,dag_id", [("process_web_log.py", "process_web_log"),
                                              ("process_web_log_python.py", "process_web_log_python")])
def test_dag_definition(filename, dag_id, tmp_path, monkeypatch):
    module = load_dag_module(filename, tmp_path, monkeypatch)
    dag = module.dag
    assert dag.dag_id == dag_id
    assert dag.schedule == timedelta(days=1)                 # daily
    assert dag.catchup is False
    args = dag.default_args
    assert {"owner", "start_date", "email"} <= set(args)     # the three required arguments
    assert isinstance(args["start_date"], datetime)          # a fixed date, never days_ago()
    assert args["retry_delay"] == timedelta(minutes=5)
    assert list(dag.tasks) == ["extract_data", "transform_data", "load_data"]
    t = dag.tasks
    assert t["extract_data"].downstream == [t["transform_data"]]
    assert t["transform_data"].downstream == [t["load_data"]]
    assert t["load_data"].downstream == []
    assert all(task.owner == "Santiago Burgos" for task in t.values())


def test_dag_ids_are_unique_across_the_folder(tmp_path, monkeypatch):
    ids = {load_dag_module(f, tmp_path, monkeypatch).dag.dag_id
           for f in ("process_web_log.py", "process_web_log_python.py")}
    assert len(ids) == 2


def test_bash_commands_use_absolute_paths(bash_dag):
    # A BashOperator runs inside a temporary folder: relative paths would vanish
    for task in bash_dag.dag.tasks.values():
        assert bash_dag.STAGING in task.bash_command
    assert bash_dag.STAGING.startswith("/")


def test_default_staging_is_the_lab_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("CAPSTONE_STAGING", raising=False)
    airflow_stub.install()
    spec = importlib.util.spec_from_file_location("pwl", os.path.join(DAGS, "process_web_log.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.STAGING == "/home/project/airflow/dags/capstone"


# ----------------------------------------------------------------- behaviour (Tasks 3, 4, 5)
def test_bash_pipeline_outputs(bash_dag, staging):
    run_bash(bash_dag)
    extracted = (staging / "extracted_data.txt").read_bytes()
    transformed = (staging / "transformed_data.txt").read_bytes()
    assert extracted.count(b"\n") == 10000 and len(extracted) == 139874
    assert transformed.count(b"\n") == 9918 and len(transformed) == 138644
    assert b"198.46.149.143\n" not in b"\n" + transformed
    with tarfile.open(staging / "weblog.tar") as tar:
        assert tar.getnames() == ["transformed_data.txt"]     # bare name: -C worked
        assert tar.extractfile("transformed_data.txt").read() == transformed


def test_python_pipeline_outputs(python_dag):
    run_python(python_dag)
    with tarfile.open(python_dag.LOADED_DATA) as tar:
        assert tar.getnames() == ["transformed_data.txt"]
        assert tar.extractfile("transformed_data.txt").read().count(b"\n") == 9918


def test_bash_and_python_are_byte_identical(bash_dag, python_dag, staging):
    run_bash(bash_dag)
    run_python(python_dag)
    for name in ("extracted_data.txt", "transformed_data.txt"):
        bash_bytes = (staging / name).read_bytes()
        python_bytes = open(os.path.join(python_dag.STAGING, name), "rb").read()
        assert bash_bytes == python_bytes, name


def test_reruns_are_idempotent(bash_dag, staging):
    run_bash(bash_dag)
    first = {n: (staging / n).read_bytes() for n in ("extracted_data.txt", "transformed_data.txt")}
    run_bash(bash_dag)
    for name, content in first.items():
        assert (staging / name).read_bytes() == content     # ">" rewrites, never appends
    with tarfile.open(staging / "weblog.tar") as tar:
        assert len(tar.getnames()) == 1                       # "-c" creates, never appends a second copy


def test_python_reruns_are_idempotent(python_dag):
    run_python(python_dag)
    run_python(python_dag)
    with open(python_dag.TRANSFORMED_DATA, "rb") as f:
        assert f.read().count(b"\n") == 9918                 # "w" rewrites, never appends
    with tarfile.open(python_dag.LOADED_DATA) as tar:
        assert tar.getnames() == ["transformed_data.txt"]     # "w", not "a": one member after two runs


def test_grep_fails_loudly_when_nothing_is_left(bash_dag, staging):
    # grep exits 1 when it outputs no lines; a BashOperator marks that task as failed
    (staging / "extracted_data.txt").write_text("198.46.149.143\n" * 3)
    result = subprocess.run(["bash", "-c", bash_dag.dag.tasks["transform_data"].bash_command])
    assert result.returncode == 1


def test_pandas_style_quote_parsing_would_lose_a_line():
    # Why extract_data splits lines instead of reading the log as a CSV:
    # line 8899 opens a quote that never closes, so a CSV reader merges it with line 8900.
    import csv
    with open(LOG, encoding="utf-8") as f:
        csv_rows = sum(1 for _ in csv.reader(f, delimiter=" "))
    assert csv_rows == 9999
