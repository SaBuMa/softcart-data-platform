"""Stage 5a: the incremental sync, tested against two in-memory SQLite databases.

SQLite stands in for MySQL and PostgreSQL; a thin wrapper translates the drivers'
%s placeholders into SQLite's ?. The data is the real sales.sql and sales.csv.
"""
import csv
import os
import re
import sqlite3

import pytest

import automation
from conftest import DATA


class PercentS:
    """Wrap a sqlite3 connection so %s placeholders work, as in mysql.connector and psycopg2."""

    def __init__(self, conn):
        self.conn = conn

    def cursor(self):
        return _Cursor(self.conn.cursor())

    def commit(self):
        self.conn.commit()


class _Cursor:
    def __init__(self, cur):
        self.cur = cur

    def execute(self, sql, params=()):
        return self.cur.execute(sql.replace("%s", "?"), params)

    def executemany(self, sql, seq):
        return self.cur.executemany(sql.replace("%s", "?"), seq)

    def fetchone(self):
        return self.cur.fetchone()

    def fetchall(self):
        return self.cur.fetchall()

    def close(self):
        self.cur.close()


WAREHOUSE_DDL = """CREATE TABLE sales_data (
    rowid INT PRIMARY KEY, product_id INT, customer_id INT,
    price DECIMAL DEFAULT 0.0 NOT NULL, quantity INT,
    timeestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL)"""


def oltp_rows():
    sql = open(os.path.join(DATA, "stage5", "sales.sql"), encoding="utf-8").read()
    return [tuple(map(int, m)) for m in re.findall(r"\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", sql)]


@pytest.fixture
def mysql_conn():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE sales_data (rowid INT PRIMARY KEY, product_id INT, customer_id INT, quantity INT)")
    conn.executemany("INSERT INTO sales_data VALUES (?, ?, ?, ?)", oltp_rows())
    return PercentS(conn)


@pytest.fixture
def pg_conn():
    conn = sqlite3.connect(":memory:")
    conn.execute(WAREHOUSE_DDL)
    with open(os.path.join(DATA, "stage5", "sales.csv"), newline="", encoding="utf-8") as f:
        rows = [(int(r["rowid"]), int(r["product_id"]), int(r["customer_id"]), int(r["price"]),
                 int(r["quantity"]), r["timestamp"].strip()) for r in csv.DictReader(f)]
    conn.executemany("INSERT INTO sales_data VALUES (?, ?, ?, ?, ?, ?)", rows)
    return PercentS(conn)


def count_and_max(conn):
    return conn.conn.execute("SELECT COUNT(*), MAX(rowid) FROM sales_data").fetchone()


def test_task1_last_rowid(pg_conn):
    assert automation.get_last_rowid(pg_conn) == 12289


def test_task1_empty_warehouse_returns_zero():
    conn = sqlite3.connect(":memory:")
    conn.execute(WAREHOUSE_DDL)
    assert automation.get_last_rowid(PercentS(conn)) == 0     # COALESCE, not None


def test_task2_latest_records(mysql_conn):
    records = automation.get_latest_records(mysql_conn, 12289)
    assert len(records) == 1650
    assert records[0][0] == 12290 and records[-1][0] == 13939
    assert [r[0] for r in records] == sorted(r[0] for r in records)   # ORDER BY rowid
    assert all(len(r) == 4 for r in records)                          # explicit columns
    assert sum(r[3] for r in records) == 4955


def test_task4_sync_and_second_run(mysql_conn, pg_conn):
    assert count_and_max(pg_conn) == (12186, 12289)
    assert automation.sync(mysql_conn, pg_conn) == (12289, 1650, 1650)
    assert count_and_max(pg_conn) == (13836, 13939)
    assert automation.sync(mysql_conn, pg_conn) == (13939, 0, 0)      # idempotent
    assert count_and_max(pg_conn) == (13836, 13939)


def test_task4_columns_land_in_the_right_place(mysql_conn, pg_conn):
    automation.sync(mysql_conn, pg_conn)
    row = pg_conn.conn.execute(
        "SELECT product_id, customer_id, price, quantity FROM sales_data WHERE rowid = 12290").fetchone()
    assert row == (6715, 80213, 0.0, 1)        # quantity in quantity; price from its DEFAULT
    total = pg_conn.conn.execute("SELECT SUM(quantity) FROM sales_data WHERE rowid > 12289").fetchone()[0]
    assert total == 4955                        # contents, not just counts


def test_empty_warehouse_copies_everything(mysql_conn):
    conn = sqlite3.connect(":memory:")
    conn.execute(WAREHOUSE_DDL)
    assert automation.sync(mysql_conn, PercentS(conn)) == (0, 13836, 13836)


def test_duplicate_rows_are_rejected(mysql_conn, pg_conn):
    records = automation.get_latest_records(mysql_conn, 13938)
    automation.insert_records(pg_conn, records)
    with pytest.raises(sqlite3.IntegrityError):              # rowid PRIMARY KEY guards the warehouse
        automation.insert_records(pg_conn, records)
