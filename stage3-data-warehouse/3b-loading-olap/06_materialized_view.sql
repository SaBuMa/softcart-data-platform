-- Stage 3b · Task 8: the MQT total_sales_per_country (country, total_sales)
-- A materialized view is a photograph of a window: fast to read, frozen until refreshed.

CREATE MATERIALIZED VIEW IF NOT EXISTS total_sales_per_country AS
SELECT
    dco.country,
    SUM(fs.amount) AS total_sales
FROM "FactSales" fs
JOIN "DimCountry" dco ON dco.countryid = fs.countryid
GROUP BY dco.country
WITH DATA;

REFRESH MATERIALIZED VIEW total_sales_per_country;

SELECT * FROM total_sales_per_country ORDER BY country;                      -- the view has no ORDER BY of its own
SELECT COUNT(*), SUM(total_sales) FROM total_sales_per_country;             -- 56 | 1201006258

-- IF NOT EXISTS keeps an OUTDATED definition if the query changes. To change it:
-- DROP MATERIALIZED VIEW IF EXISTS total_sales_per_country;  then CREATE again.
