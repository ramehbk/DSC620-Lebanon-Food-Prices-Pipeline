
from pathlib import Path
import json
import pandas as pd

LABEL = "Food and non-alcoholic beverages"
VERSION = "00ebb49673e4"

def extract_month(payload, year, month):
    period = (
        payload.get("data", {})
        .get(str(year), {})
        .get(str(month), {})
    )

    rows = (
        period.get("cpi", {})
        .get("lebanon", {})
        .get("rows", [])
    )

    if not isinstance(rows, list):
        raise ValueError(
            f"Unexpected CAS rows for {year}-{month:02d}"
        )

    matches = [
        row for row in rows
        if isinstance(row, dict)
        and row.get("code") == "D01"
    ]

    if not matches:
        return None

    def measurements(row):
        values = row.get("values") or {}
        calc = row.get("calc") or {}

        return (
            values.get("current_index"),
            calc.get("mc"),
            calc.get("yc")
        )

    first = measurements(matches[0])

    if any(measurements(row) != first for row in matches[1:]):
        raise ValueError(
            f"Conflicting CAS D01 rows: {year}-{month:02d}"
        )

    # Prefer the newer classification when duplicate
    # records contain identical measurements.
    selected = max(
        matches,
        key=lambda row: (
            row.get("classification_id") is not None,
            row.get("classification_id") or -1
        )
    )

    return selected

def transform_cas_cpi(raw_dir, output_path):
    raw_dir = Path(raw_dir)

    bootstrap = json.loads(
        (raw_dir / "cas_cpi_bootstrap_original.json")
        .read_text(encoding="utf-8")
    )

    version = bootstrap.get("dataset_version")

    if version != VERSION:
        raise ValueError(
            f"Unexpected CAS dataset version: {version}"
        )

    records = []

    months = pd.date_range(
        "2019-01-01",
        "2026-09-01",
        freq="MS"
    )

    for date in months:
        year = date.year
        month = date.month

        if date < pd.Timestamp("2020-08-01"):
            filename = (
                f"cas_cpi_{year}_{month:02d}_original.json"
            )

            payload = json.loads(
                (raw_dir / filename).read_text(
                    encoding="utf-8"
                )
            )
        else:
            payload = bootstrap

        if payload.get("dataset_version") != VERSION:
            raise ValueError(
                f"CAS version mismatch for {date:%Y-%m}"
            )

        row = extract_month(payload, year, month)

        values = (row.get("values") or {}) if row else {}
        calc = (row.get("calc") or {}) if row else {}

        records.append({
            "month": date,
            "cpi_code": "D01",
            "cpi_label": LABEL,
            "geography": "Lebanon",
            "food_cpi_index": values.get("current_index"),
            "food_cpi_monthly_change_pct": calc.get("mc"),
            "food_cpi_yearly_change_pct": calc.get("yc"),
            "classification_id": (
                row.get("classification_id") if row else None
            ),
            "source_dataset_version": version,
            "observation_status": (
                "observed" if row else "missing_from_source"
            )
        })

    result = pd.DataFrame(records)

    numeric_columns = [
        "food_cpi_index",
        "food_cpi_monthly_change_pct",
        "food_cpi_yearly_change_pct",
        "classification_id"
    ]

    for column in numeric_columns:
        result[column] = pd.to_numeric(
            result[column], errors="coerce"
        )

    if result["month"].duplicated().any():
        raise ValueError("Duplicate CAS months")

    if len(result) != 93:
        raise ValueError("Unexpected CAS month count")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    result.to_parquet(output_path, index=False)

    return result
