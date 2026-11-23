
from pathlib import Path
import importlib.util

import duckdb
import pytest


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/processed/pipeline_warehouse.duckdb"
CHECK_SQL = ROOT / "src/warehouse/warehouse_quality_checks.sql"


def load_checker():
    path = ROOT / "src/quality/warehouse_checks.py"
    spec = importlib.util.spec_from_file_location(
        "warehouse_checks_test", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.run_warehouse_checks


def test_expected_star_schema_tables():
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        tables = {
            row[0] for row in con.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'main'
                  AND table_type = 'BASE TABLE'
            """).fetchall()
        }

    assert tables == {
        "dim_date",
        "dim_market",
        "dim_commodity",
        "fact_food_prices",
        "wfp_quarantine",
    }


def test_expected_analytical_views():
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        views = {
            row[0] for row in con.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'main'
                  AND table_type = 'VIEW'
            """).fetchall()
        }

    assert views == {
        "vw_food_prices_detail",
        "vw_monthly_commodity_prices",
        "vw_market_commodity_prices",
        "vw_monthly_macro_indicators",
        "vw_yearly_coverage",
    }


def test_warehouse_has_no_orphan_keys():
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        orphan_count = con.execute("""
            SELECT COUNT(*)
            FROM fact_food_prices f
            LEFT JOIN dim_date d
                ON f.date_key = d.date_key
            LEFT JOIN dim_market m
                ON f.market_key = m.market_key
            LEFT JOIN dim_commodity c
                ON f.commodity_key = c.commodity_key
            WHERE d.date_key IS NULL
               OR m.market_key IS NULL
               OR c.commodity_key IS NULL
        """).fetchone()[0]

    assert orphan_count == 0


def test_warehouse_passes_all_20_checks(tmp_path):
    checker = load_checker()

    report = checker(
        DATABASE,
        CHECK_SQL,
        tmp_path / "warehouse_quality.json"
    )

    assert report["total_checks"] == 20
    assert report["passed_checks"] == 20
    assert report["overall_pass"] is True


def test_warehouse_checker_detects_corrupted_data(tmp_path):
    checker = load_checker()

    # Create a small temporary database with invalid
    # warehouse content, never modifying the real database.
    test_db = tmp_path / "corrupted.duckdb"

    with duckdb.connect(str(test_db)) as con:
        con.execute("""
            CREATE TABLE fact_food_prices (
                price_standard_lbp DOUBLE
            )
        """)
        con.execute("""
            INSERT INTO fact_food_prices
            VALUES (-100)
        """)

    report = checker(
        test_db,
        CHECK_SQL,
        tmp_path / "corrupted_quality.json"
    )

    assert report["overall_pass"] is False
    assert report["failed_checks"] > 0

    negative_price_check = next(
        item for item in report["checks"]
        if item["description"]
        == "All standardized prices are positive"
    )

    assert negative_price_check["passed"] is False


def test_quarantine_table_has_rejection_metadata():
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        columns = {
            row[1] for row in con.execute(
                "PRAGMA table_info('wfp_quarantine')"
            ).fetchall()
        }

        count = con.execute(
            "SELECT COUNT(*) FROM wfp_quarantine"
        ).fetchone()[0]

    assert "source_row_number" in columns
    assert "rejection_reason" in columns
    assert count == 0
