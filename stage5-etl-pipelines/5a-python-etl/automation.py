"""Stage 5a · incremental sync from the MySQL OLTP database to the PostgreSQL warehouse.

The accountant's daily visit: check the number on the last receipt filed in the
warehouse, ask the cash register (MySQL) only for the receipts after it, and file them.

    get_last_rowid()  ->  12289            (warehouse, PostgreSQL)
    get_latest_records(12289)  ->  1,650 rows   (OLTP, MySQL)
    insert_records(rows)       ->  warehouse now 13,836 rows = MySQL

Credentials come from environment variables, never from this file:
    MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE (default "sales")
    PG_HOST, PG_PORT (default 5432), PG_USER, PG_PASSWORD, PG_DATABASE (default "sales")

Unlike the lab scaffold, each function receives its connection as an argument,
so the same logic can be tested against any DB-API connection (see tests/).
"""

import os


def get_last_rowid(pg_conn):
    """Return the last rowid in the warehouse, or 0 when the warehouse is empty.

    MAX over no rows still returns one row, (NULL,); COALESCE turns it into 0,
    so an empty warehouse copies everything instead of crashing or silently
    comparing rowid > NULL (never true).
    """
    cursor = pg_conn.cursor()
    cursor.execute("SELECT COALESCE(MAX(rowid), 0) FROM sales_data;")
    last_rowid = cursor.fetchone()[0]      # fetchone() returns a tuple: (12289,)
    cursor.close()
    return last_rowid


def get_latest_records(mysql_conn, rowid):
    """Return every OLTP record with a rowid greater than `rowid`, oldest first.

    Explicit columns fix the shape of each record; ORDER BY rowid makes every
    load end at a clean cut, so a failed run can resume from get_last_rowid().
    The value goes through a %s placeholder, never an f-string.
    """
    cursor = mysql_conn.cursor()
    cursor.execute(
        "SELECT rowid, product_id, customer_id, quantity "
        "FROM sales_data WHERE rowid > %s ORDER BY rowid;",
        (rowid,),
    )
    records = cursor.fetchall()
    cursor.close()
    return records


def insert_records(pg_conn, records):
    """Insert all records into the warehouse in one transaction (all or nothing).

    The column list is mandatory: without it PostgreSQL fills by position and
    quantity would land in price, silently. price and timeestamp take their
    DEFAULTs, because the OLTP table has neither column.
    """
    cursor = pg_conn.cursor()
    cursor.executemany(
        "INSERT INTO sales_data (rowid, product_id, customer_id, quantity) "
        "VALUES (%s, %s, %s, %s)",
        records,
    )
    pg_conn.commit()
    cursor.close()
    return len(records)


def sync(mysql_conn, pg_conn):
    """Run one incremental load and return (last_rowid, new_rows, inserted)."""
    last_rowid = get_last_rowid(pg_conn)
    new_records = get_latest_records(mysql_conn, last_rowid)
    inserted = insert_records(pg_conn, new_records)
    return last_rowid, len(new_records), inserted


def main():
    import mysql.connector   # imported here so the module loads without the drivers
    import psycopg2

    mysql_conn = mysql.connector.connect(
        host=os.environ["MYSQL_HOST"],
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ.get("MYSQL_DATABASE", "sales"),
    )
    pg_conn = psycopg2.connect(
        host=os.environ["PG_HOST"],
        port=os.environ.get("PG_PORT", "5432"),
        user=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
        database=os.environ.get("PG_DATABASE", "sales"),
    )
    try:
        last_rowid, new_rows, inserted = sync(mysql_conn, pg_conn)
        print("Last row id on production datawarehouse = ", last_rowid)
        print("New rows on staging datawarehouse = ", new_rows)
        print("New rows inserted into production datawarehouse = ", inserted)
    finally:
        mysql_conn.close()   # disconnect from MySQL
        pg_conn.close()      # disconnect from PostgreSQL


if __name__ == "__main__":
    main()
