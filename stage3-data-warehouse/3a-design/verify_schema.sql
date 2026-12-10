-- Stage 3a · verification (run in the "staging" database)

SELECT current_database();                                  -- staging

SELECT table_name FROM information_schema.tables
WHERE table_schema = 'public' ORDER BY table_name;          -- 5 tables

SELECT conname, conrelid::regclass AS from_table, confrelid::regclass AS to_table
FROM pg_constraint WHERE contype = 'f';                     -- exactly 4 foreign keys

-- The protection test: must FAIL (no such date) and save nothing
-- INSERT INTO softcartfactsales VALUES (1, 20210220, 1, 1, 99, 9.99);
-- ERROR: ... violates foreign key constraint "softcartfactsales_dateid_fkey"

-- If the ERD tool's script ran twice, ADD FOREIGN KEY duplicates appear (..._fkey1). Remove each:
-- ALTER TABLE softcartfactsales DROP CONSTRAINT softcartfactsales_dateid_fkey1;
