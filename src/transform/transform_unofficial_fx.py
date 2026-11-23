
from pathlib import Path
import pandas as pd

def transform_unofficial_fx(raw_path, output_path):
    df = pd.read_csv(raw_path)

    required = {
        "DATES",
        "mkt_name",
        "exchange_rate_unofficial"
    }

    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            f"Missing unofficial FX columns: {sorted(missing)}"
        )

    df["DATES"] = pd.to_datetime(
        df["DATES"], errors="coerce"
    )

    df["exchange_rate_unofficial"] = pd.to_numeric(
        df["exchange_rate_unofficial"],
        errors="coerce"
    )

    # Use the national Market Average series.
    df = df.loc[
        (df["mkt_name"].astype(str).str.strip() == "Market Average")
        & (df["DATES"] >= "2019-01-01")
    ].copy()

    df["month"] = (
        df["DATES"].dt.to_period("M").dt.to_timestamp()
    )

    df = df.rename(columns={
        "exchange_rate_unofficial":
            "unofficial_fx_lbp_per_usd"
    })

    df = df[
        ["month", "unofficial_fx_lbp_per_usd"]
    ].copy()

    if df["month"].isna().any():
        raise ValueError("Invalid FX dates")

    if df["unofficial_fx_lbp_per_usd"].isna().any():
        raise ValueError("Missing unofficial FX values")

    if (df["unofficial_fx_lbp_per_usd"] <= 0).any():
        raise ValueError("Nonpositive unofficial FX values")

    if df["month"].duplicated().any():
        raise ValueError("Duplicate unofficial FX months")

    df = df.sort_values("month").reset_index(drop=True)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_parquet(output_path, index=False)

    return df
