-- Stage 1 · Task 4: index on the timestamp column, then list and test it

USE sales;

CREATE INDEX ts ON sales_data(`timestamp`);
SHOW INDEX FROM sales_data;            -- Non_unique 1 · Cardinality 2605 · BTREE

-- Prove the index is USED, not just that it exists
EXPLAIN SELECT COUNT(*) FROM sales_data GROUP BY `timestamp`;              -- type index, 2605 rows, "Using index"
EXPLAIN SELECT * FROM sales_data WHERE `timestamp` > '2020-09-05 17:00:00'; -- type range, ~207 rows
