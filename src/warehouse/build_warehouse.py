
from pathlib import Path
import duckdb

def build_warehouse(integrated_path, database_path, views_sql_path):
    integrated_path = Path(integrated_path).resolve()
    database_path = Path(database_path).resolve()
    views_sql_path = Path(views_sql_path).resolve()

    if not integrated_path.exists():
        raise FileNotFoundError(integrated_path)

    if not views_sql_path.exists():
        raise FileNotFoundError(views_sql_path)


    if database_path.name == "lebanon_food_prices.duckdb":
        raise ValueError(
            "Refusing to overwrite the validated reference warehouse"
        )

    database_path.parent.mkdir(parents=True, exist_ok=True)

    # This function rebuilds its destination from scratch.
    # Never pass the validated warehouse path during testing.
    if database_path.exists():
        database_path.unlink()

    con = duckdb.connect(str(database_path))

    try:
        con.execute(
            "CREATE TEMP TABLE source_data AS "
            "SELECT * FROM read_parquet(?)",
            [str(integrated_path)]
        )

        con.execute("""
            CREATE TABLE dim_date (
                month TIMESTAMP_NS,
                date_key BIGINT PRIMARY KEY,
                year INTEGER,
                quarter INTEGER,
                month_number INTEGER,
                month_name VARCHAR
            )
        """)

        con.execute("""
            INSERT INTO dim_date
            SELECT DISTINCT
                month,
                CAST(strftime(month, '%Y%m') AS BIGINT),
                CAST(year(month) AS INTEGER),
                CAST(quarter(month) AS INTEGER),
                CAST(month(month) AS INTEGER),
                strftime(month, '%B')
            FROM source_data
            ORDER BY month
        """)

        con.execute("""
            CREATE TABLE dim_market (
                market_key BIGINT PRIMARY KEY,
                market VARCHAR,
                admin1 VARCHAR,
                admin2 VARCHAR,
                latitude DOUBLE,
                longitude DOUBLE
            )
        """)

        con.execute("""
            INSERT INTO dim_market
            SELECT
                CAST(market_id AS BIGINT),
                first(market ORDER BY month),
                first(admin1 ORDER BY month),
                first(admin2 ORDER BY month),
                first(latitude ORDER BY month),
                first(longitude ORDER BY month)
            FROM source_data
            GROUP BY market_id
            ORDER BY market_id
        """)

        con.execute("""
            CREATE TABLE dim_commodity (
                commodity_key BIGINT PRIMARY KEY,
                commodity VARCHAR,
                category VARCHAR,
                unit VARCHAR,
                standard_unit VARCHAR,
                package_quantity DOUBLE
            )
        """)

        con.execute("""
            INSERT INTO dim_commodity
            SELECT
                CAST(commodity_id AS BIGINT),
                first(commodity ORDER BY month),
                first(category ORDER BY month),
                first(unit ORDER BY month),
                first(standard_unit ORDER BY month),
                first(package_quantity ORDER BY month)
            FROM source_data
            GROUP BY commodity_id
            ORDER BY commodity_id
        """)

        con.execute("""
            CREATE TABLE fact_food_prices (
                food_price_fact_key BIGINT PRIMARY KEY,
                date_key BIGINT NOT NULL
                    REFERENCES dim_date(date_key),
                market_key BIGINT NOT NULL
                    REFERENCES dim_market(market_key),
                commodity_key BIGINT NOT NULL
                    REFERENCES dim_commodity(commodity_key),
                date TIMESTAMP,
                price DOUBLE,
                usdprice DOUBLE,
                price_standard_lbp DOUBLE,
                price_standard_usd_unofficial DOUBLE,
                unofficial_fx_lbp_per_usd DOUBLE,
                official_fx_lbp_per_usd DOUBLE,
                fx_unofficial_to_official_ratio DOUBLE,
                food_cpi_index DOUBLE,
                food_cpi_monthly_change_pct DOUBLE,
                food_cpi_yearly_change_pct DOUBLE,
                UNIQUE(date_key, market_key, commodity_key)
            )
        """)

        con.execute("""
            INSERT INTO fact_food_prices
            SELECT
                CAST(
                    row_number() OVER (
                        ORDER BY month, market_id, commodity_id
                    ) AS BIGINT
                ) AS food_price_fact_key,
                CAST(strftime(month, '%Y%m') AS BIGINT),
                CAST(market_id AS BIGINT),
                CAST(commodity_id AS BIGINT),
                CAST(date AS TIMESTAMP),
                CAST(price AS DOUBLE),
                CAST(usdprice AS DOUBLE),
                CAST(price_standard_lbp AS DOUBLE),
                CAST(price_standard_usd_unofficial AS DOUBLE),
                CAST(unofficial_fx_lbp_per_usd AS DOUBLE),
                CAST(official_fx_lbp_per_usd AS DOUBLE),
                CAST(fx_unofficial_to_official_ratio AS DOUBLE),
                CAST(food_cpi_index AS DOUBLE),
                CAST(food_cpi_monthly_change_pct AS DOUBLE),
                CAST(food_cpi_yearly_change_pct AS DOUBLE)
            FROM source_data
            ORDER BY month, market_id, commodity_id
        """)

        # Store rejected WFP records separately from the fact table.
        quarantine_path = (
            database_path.parent / "wfp_quarantine.parquet"
        )

        if not quarantine_path.exists():
            raise FileNotFoundError(
                f"Missing quarantine dataset: {quarantine_path}"
            )

        con.execute(
            "CREATE TABLE wfp_quarantine AS "
            "SELECT * FROM read_parquet(?)",
            [str(quarantine_path)]
        )

        # Use the saved, previously validated view definitions.
        views_sql = views_sql_path.read_text(encoding="utf-8")
        con.execute(views_sql)

        return {
            table: con.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]
            for table in [
                "dim_date",
                "dim_market",
                "dim_commodity",
                "fact_food_prices",
                "wfp_quarantine",
                "vw_food_prices_detail",
                "vw_monthly_commodity_prices",
                "vw_market_commodity_prices",
                "vw_monthly_macro_indicators",
                "vw_yearly_coverage"
            ]
        }

    finally:
        con.close()
