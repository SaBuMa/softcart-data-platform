-- Stage 5a · the warehouse table (PostgreSQL, database "sales")
-- price and timeestamp need DEFAULTs: rows synced from MySQL arrive without them.
-- "timeestamp" is spelled exactly as in the brief.

CREATE TABLE IF NOT EXISTS sales_data (
    rowid        INT PRIMARY KEY,          -- rejects a row that arrives twice
    product_id   INT,
    customer_id  INT,
    price        decimal DEFAULT 0.0 NOT NULL,                                       -- bare decimal keeps any precision
    quantity     INT,
    timeestamp   timestamp without time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Load sales.csv with pgAdmin Import/Export (Header on) from /var/lib/pgadmin/, or with psql:
-- \copy sales_data (rowid, product_id, customer_id, price, quantity, timeestamp) FROM 'sales.csv' CSV HEADER

SELECT COUNT(*), MAX(rowid) FROM sales_data;   -- 12186 | 12289 before the sync

-- After the sync, verify contents, not just counts (run the same query in MySQL):
SELECT COUNT(*), SUM(quantity) FROM sales_data WHERE rowid > 12289;   -- 1650 | 4955
