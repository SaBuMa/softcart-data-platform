-- Stage 3b · data quality findings in the provided DimDate.csv (documented, not changed)

-- Bug 1: month and day swapped in "date" (264 rows; 2019 is clean)
SELECT COUNT(*) FROM "DimDate" WHERE date <> MAKE_DATE(year, month, day);               -- 264
-- 132 swappable pairs per year (12×12 − 12 self-swaps) × 2 affected years = 264

-- Bug 2: the last day of each quarter carries the NEXT quarter's number (12 rows)
SELECT dateid, date, year, month, day, quarter
FROM "DimDate"
WHERE quarter <> EXTRACT(quarter FROM MAKE_DATE(year, month, day));                     -- 12 rows: 4 days × 3 years

-- character(50) padding: one value, inconsistent answers
SELECT length(category), octet_length(category), category || '|', concat(category, '|')
FROM "DimCategory" WHERE category = 'Books';                                            -- 5 · 50 · Books| · padded (45 spaces)
