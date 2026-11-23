CREATE OR REPLACE VIEW vw_food_prices_detail AS
SELECT
            f.food_price_fact_key,
            d.month,
            d.year,
            d.quarter,
            d.month_number,
            m.market_key,
            m.market,
            m.admin1,
            m.admin2,
            m.latitude,
            m.longitude,
            c.commodity_key,
            c.commodity,
            c.category,
            c.unit,
            c.standard_unit,
            c.package_quantity,
            f.price_standard_lbp,
            f.price_standard_usd_unofficial,
            f.unofficial_fx_lbp_per_usd,
            f.official_fx_lbp_per_usd,
            f.fx_unofficial_to_official_ratio,
            f.food_cpi_index,
            f.food_cpi_monthly_change_pct,
            f.food_cpi_yearly_change_pct
        FROM fact_food_prices f
        JOIN dim_date d ON f.date_key = d.date_key
        JOIN dim_market m ON f.market_key = m.market_key
        JOIN dim_commodity c ON f.commodity_key = c.commodity_key;

CREATE OR REPLACE VIEW vw_monthly_commodity_prices AS
SELECT
            month,
            year,
            commodity_key,
            commodity,
            standard_unit,
            COUNT(*) AS observations,
            COUNT(DISTINCT market_key) AS markets_covered,
            AVG(price_standard_lbp) AS avg_price_lbp,
            MEDIAN(price_standard_lbp) AS median_price_lbp,
            AVG(price_standard_usd_unofficial) AS avg_price_usd,
            MEDIAN(price_standard_usd_unofficial) AS median_price_usd
        FROM vw_food_prices_detail
        GROUP BY
            month, year, commodity_key, commodity, standard_unit;

CREATE OR REPLACE VIEW vw_market_commodity_prices AS
SELECT
            month,
            year,
            market_key,
            market,
            admin1,
            commodity_key,
            commodity,
            standard_unit,
            AVG(price_standard_lbp) AS avg_price_lbp,
            AVG(price_standard_usd_unofficial) AS avg_price_usd,
            COUNT(*) AS observations
        FROM vw_food_prices_detail
        GROUP BY
            month, year, market_key, market, admin1,
            commodity_key, commodity, standard_unit;

CREATE OR REPLACE VIEW vw_monthly_macro_indicators AS
SELECT
            month,
            year,
            MAX(unofficial_fx_lbp_per_usd) AS unofficial_fx_lbp_per_usd,
            MAX(official_fx_lbp_per_usd) AS official_fx_lbp_per_usd,
            MAX(fx_unofficial_to_official_ratio)
                AS fx_unofficial_to_official_ratio,
            MAX(food_cpi_index) AS food_cpi_index,
            MAX(food_cpi_monthly_change_pct)
                AS food_cpi_monthly_change_pct,
            MAX(food_cpi_yearly_change_pct)
                AS food_cpi_yearly_change_pct,
            COUNT(DISTINCT market_key) AS markets_covered,
            COUNT(DISTINCT commodity_key) AS commodities_covered,
            COUNT(*) AS food_price_observations
        FROM vw_food_prices_detail
        GROUP BY month, year;

CREATE OR REPLACE VIEW vw_yearly_coverage AS
SELECT
            year,
            COUNT(*) AS observations,
            COUNT(DISTINCT month) AS months_covered,
            COUNT(DISTINCT market_key) AS markets_covered,
            COUNT(DISTINCT commodity_key) AS commodities_covered
        FROM vw_food_prices_detail
        GROUP BY year;