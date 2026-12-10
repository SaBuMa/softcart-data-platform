-- Stage 3b · Task 7: CUBE (year, country, average sales)
-- Every combination: ROLLUP's 172 rows + 56 per-country rows across all years = 228 rows.
-- A subtotal's average comes from the raw orders, never from an average of averages.

SELECT
    dd.year,
    dco.country,
    ROUND(AVG(fs.amount), 2) AS avgsales     -- no quoted alias with spaces
FROM "FactSales" fs
JOIN "DimCountry" dco ON dco.countryid = fs.countryid
JOIN "DimDate"    dd  ON dd.dateid     = fs.dateid
GROUP BY CUBE (dd.year, dco.country)
ORDER BY dd.year, dco.country;
-- Expected: 2019 3999.69 · 2020 3995.23 · 2021 4015.18 · grand total 4003.35
