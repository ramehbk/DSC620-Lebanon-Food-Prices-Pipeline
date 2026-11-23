-- Fact table contains 6935 rows
SELECT COUNT(*) = 6935 FROM fact_food_prices;

-- Date dimension contains 92 rows
SELECT COUNT(*) = 92 FROM dim_date;

-- Market dimension contains 27 rows
SELECT COUNT(*) = 27 FROM dim_market;

-- Commodity dimension contains 7 rows
SELECT COUNT(*) = 7 FROM dim_commodity;

-- Date dimension keys are unique
SELECT COUNT(*) = COUNT(DISTINCT date_key)
        FROM dim_date;

-- Market dimension keys are unique
SELECT COUNT(*) = COUNT(DISTINCT market_key)
        FROM dim_market;

-- Commodity dimension keys are unique
SELECT COUNT(*) = COUNT(DISTINCT commodity_key)
        FROM dim_commodity;

-- Fact surrogate keys are unique
SELECT COUNT(*) = COUNT(DISTINCT food_price_fact_key)
        FROM fact_food_prices;

-- Fact business grain is unique
SELECT COUNT(*) = (
            SELECT COUNT(*)
            FROM (
                SELECT date_key, market_key, commodity_key
                FROM fact_food_prices
                GROUP BY 1, 2, 3
            )
        )
        FROM fact_food_prices;

-- No orphan date foreign keys
SELECT COUNT(*) = 0
        FROM fact_food_prices f
        LEFT JOIN dim_date d ON f.date_key = d.date_key
        WHERE d.date_key IS NULL;

-- No orphan market foreign keys
SELECT COUNT(*) = 0
        FROM fact_food_prices f
        LEFT JOIN dim_market m ON f.market_key = m.market_key
        WHERE m.market_key IS NULL;

-- No orphan commodity foreign keys
SELECT COUNT(*) = 0
        FROM fact_food_prices f
        LEFT JOIN dim_commodity c
            ON f.commodity_key = c.commodity_key
        WHERE c.commodity_key IS NULL;

-- All standardized prices are positive
SELECT COUNT(*) = 0
        FROM fact_food_prices
        WHERE price_standard_lbp <= 0
           OR price_standard_lbp IS NULL;

-- All unofficial FX rates are positive
SELECT COUNT(*) = 0
        FROM fact_food_prices
        WHERE unofficial_fx_lbp_per_usd <= 0
           OR unofficial_fx_lbp_per_usd IS NULL;

-- Exactly 63 missing CPI records
SELECT COUNT(*) = 63
        FROM fact_food_prices
        WHERE food_cpi_index IS NULL;

-- Missing CPI occurs only in May 2020
SELECT COUNT(*) = 0
        FROM fact_food_prices f
        JOIN dim_date d ON f.date_key = d.date_key
        WHERE f.food_cpi_index IS NULL
          AND d.date_key <> 202005;

-- Exactly 320 missing official FX records
SELECT COUNT(*) = 320
        FROM fact_food_prices
        WHERE official_fx_lbp_per_usd IS NULL;

-- Missing official FX occurs only in 2026
SELECT COUNT(*) = 0
        FROM fact_food_prices f
        JOIN dim_date d ON f.date_key = d.date_key
        WHERE f.official_fx_lbp_per_usd IS NULL
          AND d.year <> 2026;

-- Full star join preserves fact count
SELECT (
            SELECT COUNT(*)
            FROM fact_food_prices f
            JOIN dim_date d ON f.date_key = d.date_key
            JOIN dim_market m ON f.market_key = m.market_key
            JOIN dim_commodity c
                ON f.commodity_key = c.commodity_key
        ) = (
            SELECT COUNT(*) FROM fact_food_prices
        );

-- USD conversions are consistent
SELECT COUNT(*) = 0
        FROM fact_food_prices
        WHERE ABS(
            price_standard_usd_unofficial -
            price_standard_lbp / unofficial_fx_lbp_per_usd
        ) > 0.000001
           OR price_standard_usd_unofficial IS NULL;