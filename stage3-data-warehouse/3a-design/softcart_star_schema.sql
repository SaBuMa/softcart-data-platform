-- Stage 3a · SoftCart star schema (PostgreSQL, database "staging")
-- One fact table (one row per order) and four dimensions.
-- Unquoted names are stored in lowercase (softcartDimDate → softcartdimdate).

BEGIN;   -- all or nothing: the schema is never half built

CREATE TABLE IF NOT EXISTS softcartDimDate (
    dateid       INT PRIMARY KEY,   -- YYYYMMDD, e.g. 20210220; an INT key allows an "Unknown" row (-1)
    fulldate     DATE,              -- not "date": that is also a type name
    year         INT,
    quarter      INT,               -- 1 to 4; added after checking the quarterly report
    quartername  VARCHAR(20),       -- Q1 to Q4
    month        INT,               -- 1 to 12: the number sorts, the name displays
    monthname    VARCHAR(20),
    day          INT,
    weekday      INT,               -- ISO: 1 = Monday ... 7 = Sunday (EXTRACT(ISODOW ...))
    weekdayname  VARCHAR(20)
);

CREATE TABLE IF NOT EXISTS softcartDimCategory (
    categoryid    INT PRIMARY KEY,
    categoryname  VARCHAR(20) NOT NULL UNIQUE    -- Movie, Song, Ebook ... one row per category
);

CREATE TABLE IF NOT EXISTS softcartDimItem (
    itemid    INT PRIMARY KEY,
    itemname  TEXT NOT NULL                      -- not UNIQUE: a book and a movie can share a title
);

CREATE TABLE IF NOT EXISTS softcartDimCountry (
    countryid    INT PRIMARY KEY,
    countryname  VARCHAR(60) NOT NULL UNIQUE     -- the longest English country names are in the 50s
);

-- Grain: one row per order. NOT NULL + REFERENCES: the address cannot be blank, and it must exist.
CREATE TABLE IF NOT EXISTS softcartFactSales (
    orderid     INT PRIMARY KEY,
    dateid      INT NOT NULL REFERENCES softcartDimDate(dateid),
    itemid      INT NOT NULL REFERENCES softcartDimItem(itemid),
    categoryid  INT NOT NULL REFERENCES softcartDimCategory(categoryid),
    countryid   INT NOT NULL REFERENCES softcartDimCountry(countryid),
    price       DECIMAL(10,2) NOT NULL           -- exact money, not the MONEY type
);

COMMIT;
