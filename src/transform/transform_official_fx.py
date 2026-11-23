
from pathlib import Path
import json
import pandas as pd

INDICATOR = "PA.NUS.FCRF"

def transform_official_fx(raw_path, output_path):
    payload = json.loads(
        Path(raw_path).read_text(encoding="utf-8")
    )

    if not isinstance(payload, list) or len(payload) != 2:
        raise ValueError("Unexpected World Bank API response")

    metadata, observations = payload

    if not isinstance(observations, list):
        raise ValueError("Missing World Bank observations")

    if metadata.get("pages", 1) != 1:
        raise ValueError(
            "World Bank response has additional pages"
        )

    records = []

    for item in observations:
        indicator = (item.get("indicator") or {}).get("id")
        country = (item.get("country") or {}).get("id")

        if indicator != INDICATOR:
            raise ValueError(
                f"Unexpected indicator: {indicator}"
            )

        if country not in ("LB", "LBN"):
            raise ValueError(
                f"Unexpected World Bank country code: {country}"
            )

        year = int(item["date"])

        if not 2019 <= year <= 2026:
            continue

        value = item.get("value")

        records.append({
            "year": year,
            "official_fx_lbp_per_usd": (
                float(value) if value is not None else None
            ),
            "indicator": indicator,
            "country": "Lebanon",
            "source": "World Bank"
        })

    df = pd.DataFrame(records)

    if df["year"].duplicated().any():
        raise ValueError("Duplicate World Bank years")

    df = df.sort_values("year").reset_index(drop=True)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_parquet(output_path, index=False)

    return df
