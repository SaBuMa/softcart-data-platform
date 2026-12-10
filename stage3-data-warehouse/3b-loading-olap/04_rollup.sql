-- Stage 3b · Task 6: ROLLUP (year, country, totalsales)
-- A ladder: each rung drops the rightmost column. 3×56 + 3 + 1 = 172 rows.

SELECT
    dd.year,
    dco.country,
    SUM(fs.amount) AS totalsales
FROM "FactSales" fs
JOIN "DimCountry" dco ON dco.countryid = fs.countryid
JOIN "DimDate"    dd  ON dd.dateid     = fs.dateid
GROUP BY ROLLUP (dd.year, dco.country)
ORDER BY dd.year, dco.country;
-- Yearly subtotals (checked against the CSVs): 2019 399,729,036 · 2020 400,441,641 · 2021 400,835,581
