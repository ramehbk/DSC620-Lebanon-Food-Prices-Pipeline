from pathlib import Path
import importlib.util

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_quarantine():
    path = ROOT / "src/quality/wfp_quarantine.py"
    spec = importlib.util.spec_from_file_location(
        "quarantine_under_test", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def quarantine_result(tmp_path):
    module = load_quarantine()

    raw = pd.read_csv(
        ROOT / "data/raw/wfp_food_prices_original.csv"
    )

    dates = pd.to_datetime(raw["date"], errors="coerce")
    commodities = pd.to_numeric(
        raw["commodity_id"], errors="coerce"
    )
    prices = pd.to_numeric(raw["price"], errors="coerce")

    valid = raw.loc[
        dates.ge("2019-01-01")
        & commodities.isin(module.COMMODITIES)
        & raw["priceflag"].eq("actual")
        & raw["pricetype"].eq("Retail")
        & raw["currency"].eq("LBP")
        & prices.gt(0)
        & raw["market_id"].notna()
    ].iloc[0].copy()

    cases = [
        ("valid", {}),
        ("bad_date", {"date": "invalid-date"}),
        ("negative_price", {"price": -50}),
        ("missing_price", {"price": None}),
        ("missing_market", {"market_id": None}),
        ("bad_commodity", {"commodity_id": "invalid-id"}),
        ("outside_scope", {"date": "2018-01-01"}),
    ]

    records = []

    for label, changes in cases:
        record = valid.copy()

        for column, value in changes.items():
            record[column] = value

        record["test_case"] = label
        records.append(record)

    synthetic = pd.DataFrame(records)
    raw_path = tmp_path / "synthetic_wfp.csv"
    output_dir = tmp_path / "processed"

    synthetic.to_csv(raw_path, index=False)

    counts = module.build_wfp_quarantine(
        raw_path, output_dir
    )

    quarantine = pd.read_parquet(
        output_dir / "wfp_quarantine.parquet"
    )

    excluded = pd.read_parquet(
        output_dir / "wfp_scope_exclusions.parquet"
    )

    return counts, quarantine, excluded


def test_invalid_records_are_quarantined(quarantine_result):
    counts, quarantine, _ = quarantine_result

    assert counts["quarantined_records"] == 5

    assert set(quarantine["test_case"]) == {
        "bad_date",
        "negative_price",
        "missing_price",
        "missing_market",
        "bad_commodity",
    }

    assert quarantine["rejection_reason"].notna().all()
    assert quarantine["rejection_reason"].str.len().gt(0).all()


def test_scope_exclusions_are_not_quarantined(quarantine_result):
    counts, quarantine, excluded = quarantine_result

    assert counts["out_of_scope_records"] == 1
    assert set(excluded["test_case"]) == {"outside_scope"}
    assert "outside_scope" not in set(quarantine["test_case"])
    assert excluded.iloc[0]["exclusion_reason"] == "before_2019"


def test_all_raw_records_reconcile(quarantine_result):
    counts, _, _ = quarantine_result

    assert counts["raw_records"] == 7
    assert counts["loaded_records"] == 1
    assert counts["quarantined_records"] == 5
    assert counts["out_of_scope_records"] == 1
    assert counts["reconciled"] is True

    assert (
        counts["loaded_records"]
        + counts["quarantined_records"]
        + counts["out_of_scope_records"]
        == counts["raw_records"]
    )
