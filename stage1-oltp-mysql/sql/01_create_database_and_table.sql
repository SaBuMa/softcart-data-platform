-- Stage 1 · Task 2: the OLTP database and its sales table
-- Column names match the brief exactly; types are design decisions (see README).

CREATE DATABASE IF NOT EXISTS sales;   -- idempotent: re-running does not fail
USE sales;

CREATE TABLE IF NOT EXISTS sales_data (
    product_id   INT,               -- whole-number ID; repeats across sales
    customer_id  INT,               -- 87 values repeat, so it cannot be a primary key
    price        DECIMAL(10,2),     -- money must be exact (bare DECIMAL = DECIMAL(10,0))
    quantity     INT,               -- whole units, 1 to 5 in this data
    `timestamp`  DATETIME           -- stored as given, no time-zone conversion
);

-- IF NOT EXISTS never updates an existing table: confirm the definition
DESCRIBE sales_data;
