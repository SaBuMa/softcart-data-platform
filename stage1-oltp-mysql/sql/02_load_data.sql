-- Stage 1 · Task 3: load oltpdata.csv and count the records
-- Requires local file loading on both sides:
--   server:  SET GLOBAL local_infile = 1;
--   client:  mysql --local-infile=1 -u root -p
-- The CSV has NO header row: do not add IGNORE 1 LINES, or the first sale is lost.

USE sales;

LOAD DATA LOCAL INFILE '/home/project/oltpdata.csv'
INTO TABLE sales_data
FIELDS TERMINATED BY ','
LINES TERMINATED BY '\n'
(product_id, customer_id, price, quantity, `timestamp`);   -- explicit column mapping

SELECT COUNT(*) FROM sales_data;                            -- expected: 2605
SELECT * FROM sales_data LIMIT 3;                           -- spot-check against the CSV
SELECT COUNT(*) FROM sales_data
WHERE `timestamp` IS NULL OR price IS NULL;                 -- expected: 0

-- Re-running the load DUPLICATES every row (no primary key): reset first with
-- TRUNCATE TABLE sales_data;
