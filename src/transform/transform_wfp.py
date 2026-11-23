
from pathlib import Path
import pandas as pd

COMMODITIES = {
    384: ("kg", 0.8),
    108: ("kg", 0.9),
    549: ("kg", 1.0),
    550: ("kg", 1.0),
    184: ("liter", 5.0),
    316: ("kg", 0.9),
    349: ("kg", 5.0),
}

def transform_wfp(raw_path, output_path):
    df = pd.read_csv(raw_path)

    required = {
        "date", "commodity_id", "market_id",
        "price", "priceflag", "pricetype", "currency"
    }
    missing = required - set(df.columns)

    if missing:
        raise ValueError(f"Missing WFP columns: {sorted(missing)}")

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["commodity_id"] = pd.to_numeric(
        df["commodity_id"], errors="coerce"
    )

    df = df.loc[
        (df["date"] >= "2019-01-01")
        & df["commodity_id"].isin(COMMODITIES)
        & (df["priceflag"] == "actual")
        & (df["pricetype"] == "Retail")
        & (df["currency"] == "LBP")
        & (df["price"] > 0)
    ].copy()

    df["commodity_id"] = df["commodity_id"].astype(int)
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()

    df["standard_unit"] = df["commodity_id"].map(
        lambda key: COMMODITIES[key][0]
    )
    df["package_quantity"] = df["commodity_id"].map(
        lambda key: COMMODITIES[key][1]
    )
    df["price_standard_lbp"] = (
        df["price"] / df["package_quantity"]
    )

    grain = ["month", "market_id", "commodity_id"]

    duplicates = int(df.duplicated(grain).sum())

    if duplicates:
        raise ValueError(
            f"WFP has {duplicates} duplicate business keys"
        )

    df = df.sort_values(grain).reset_index(drop=True)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_parquet(output_path, index=False)

    return df
