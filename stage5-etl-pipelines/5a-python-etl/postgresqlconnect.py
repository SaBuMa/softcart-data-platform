"""Stage 5a · connection test for the PostgreSQL warehouse: reads, writes nothing.

Expected output before the sync: (12186, 12289)
"""
import os

import psycopg2

conn = psycopg2.connect(
    host=os.environ["PG_HOST"],
    port=os.environ.get("PG_PORT", "5432"),
    user=os.environ["PG_USER"],
    password=os.environ["PG_PASSWORD"],
    database=os.environ.get("PG_DATABASE", "sales"),
)
cursor = conn.cursor()
cursor.execute("SELECT COUNT(*), MAX(rowid) FROM sales_data;")
for row in cursor.fetchall():
    print(row)
conn.close()
