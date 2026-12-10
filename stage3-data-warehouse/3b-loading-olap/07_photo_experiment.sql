-- Stage 3b · proving the materialized view is a photo, safely: ROLLBACK undoes the insert AND the refresh

BEGIN;
INSERT INTO "FactSales" (orderid, dateid, countryid, categoryid, amount)
SELECT MAX(orderid) + 1, 1, 1, 1, 1000000 FROM "FactSales";

SELECT total_sales FROM total_sales_per_country
WHERE country = (SELECT country FROM "DimCountry" WHERE countryid = 1);      -- old value: the photo is frozen

REFRESH MATERIALIZED VIEW total_sales_per_country;

SELECT total_sales FROM total_sales_per_country
WHERE country = (SELECT country FROM "DimCountry" WHERE countryid = 1);      -- +1,000,000: a new photo
ROLLBACK;
