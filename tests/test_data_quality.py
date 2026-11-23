
from pathlib import Path
import importlib.util
import json
import hashlib

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_function(relative_path, name):
    path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(
        path.stem, path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


@pytest.fixture(scope="module")
def validated_data():
    return pd.read_parquet(
        ROOT / "data/processed/pipeline_integrated.parquet"
    )


@pytest.fixture(scope="module")
def quality_function():
    return load_function(
        "src/quality/integration_checks.py",
        "run_quality_tests"
    )


def check_status(results, name):
    matching = results.loc[results["test"] == name]
    assert len(matching) == 1
    return matching.iloc[0]["status"]


def test_reference_dataset_passes_all_checks(
    validated_data, quality_function
):
    results = quality_function(validated_data)
    assert len(results) == 22
    assert results["status"].eq("PASS").all()


def test_duplicate_business_grain_detected(
    validated_data, quality_function
):
    corrupted = pd.concat(
        [validated_data, validated_data.iloc[[0]]],
        ignore_index=True
    )
    results = quality_function(corrupted)
    assert check_status(
        results, "Unique fact grain"
    ) == "FAIL"


def test_negative_price_detected(
    validated_data, quality_function
):
    corrupted = validated_data.copy()
    corrupted.loc[0, "price_standard_lbp"] = -100
    results = quality_function(corrupted)
    assert check_status(
        results, "Standardized LBP prices positive"
    ) == "FAIL"


def test_missing_exchange_rate_detected(
    validated_data, quality_function
):
    corrupted = validated_data.copy()
    corrupted.loc[0, "unofficial_fx_lbp_per_usd"] = None
    results = quality_function(corrupted)
    assert check_status(
        results, "Unofficial FX positive and complete"
    ) == "FAIL"


def test_incorrect_usd_conversion_detected(
    validated_data, quality_function
):
    corrupted = validated_data.copy()
    corrupted.loc[0, "price_standard_usd_unofficial"] += 100
    results = quality_function(corrupted)
    assert check_status(
        results, "USD conversion mathematically correct"
    ) == "FAIL"


def test_invalid_standard_unit_detected(
    validated_data, quality_function
):
    corrupted = validated_data.copy()
    corrupted.loc[0, "standard_unit"] = "box"
    results = quality_function(corrupted)
    assert check_status(
        results, "Valid standardized units"
    ) == "FAIL"


def test_unexpected_cpi_missing_detected(
    validated_data, quality_function
):
    corrupted = validated_data.copy()
    row = corrupted.index[
        corrupted["month"] == pd.Timestamp("2024-01-01")
    ][0]
    corrupted.loc[row, "food_cpi_index"] = None
    results = quality_function(corrupted)
    assert check_status(
        results, "CPI missing only in May 2020"
    ) == "FAIL"


def test_raw_manifest_hash_mismatch_detected(tmp_path):
    validate = load_function(
        "src/extract/validate_raw.py",
        "validate_raw_directory"
    )

    raw_file = tmp_path / "sample_original.csv"
    raw_file.write_text(
        "month,price\n2024-01,100\n",
        encoding="utf-8"
    )

    correct_hash = hashlib.sha256(
        raw_file.read_bytes()
    ).hexdigest()

    manifest = tmp_path / "sample_manifest.json"
    manifest.write_text(
        json.dumps({"sha256": correct_hash}),
        encoding="utf-8"
    )

    initial = validate(tmp_path)
    assert len(initial) == 1
    assert initial[0]["status"] == "PASS"

    raw_file.write_text(
        "month,price\n2024-01,999\n",
        encoding="utf-8"
    )

    corrupted = validate(tmp_path)
    assert corrupted[0]["status"] == "HASH_MISMATCH"
