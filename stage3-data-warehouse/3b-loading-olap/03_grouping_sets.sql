-- Stage 3b · Task 5: GROUPING SETS (country, category, totalsales)
-- A custom menu of totals: 56×5 pairs + 56 countries + 5 categories + 1 grand total = 342 rows

SELECT
    dco.country,
    dca.category,
    SUM(fs.amount) AS totalsales
FROM "FactSales" fs
JOIN "DimCountry"  dco ON dco.countryid  = fs.countryid
JOIN "DimCategory" dca ON dca.categoryid = fs.categoryid
GROUP BY GROUPING SETS (
    (dco.country, dca.category),
    (dco.country),
    (dca.category),
    ()
)
ORDER BY dco.country, dca.category;     -- each country's subtotal (NULL) right after its 5 categories
