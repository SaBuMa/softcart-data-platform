"""Stage 5a · connection test for the MySQL source: reads, writes nothing.

One query proves host, credentials, database and table at once.
Expected output: (13836, 13939)
"""
import os

import mysql.connector

connection = mysql.connector.connect(
    host=os.environ["MYSQL_HOST"],
    user=os.environ["MYSQL_USER"],
    password=os.environ["MYSQL_PASSWORD"],
    database=os.environ.get("MYSQL_DATABASE", "sales"),
)
cursor = connection.cursor()
cursor.execute("SELECT COUNT(*), MAX(rowid) FROM sales_data")
for row in cursor.fetchall():
    print(row)
connection.close()
