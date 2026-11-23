
from pathlib import Path
import pandas as pd

def integrate_sources(
    wfp_path,
    unofficial_fx_path,
    cas_cpi_path,
    official_fx_path,
    output_path
):
    wfp = pd.read_parquet(wfp_path)
    unofficial = pd.read_parquet(unofficial_fx_path)
    cas = pd.read_parquet(cas_cpi_path)
    official = pd.read_parquet(official_fx_path)

    grain = ["month", "market_id", "commodity_id"]

    if wfp.duplicated(grain).any():
        raise ValueError("Duplicate WFP business keys")

    if unofficial["month"].duplicated().any():
        raise ValueError("Duplicate unofficial FX months")

    if cas["month"].duplicated().any():
        raise ValueError("Duplicate CAS months")

    if official["year"].duplicated().any():
        raise ValueError("Duplicate official FX years")

    result = wfp.merge(
        unofficial,
        on="month",
        how="left",
        validate="many_to_one"
    )

    if len(result) != len(wfp):
        raise ValueError("Row count changed after FX join")

    result["price_standard_usd_unofficial"] = (
        result["price_standard_lbp"]
        / result["unofficial_fx_lbp_per_usd"]
    )

    # CAS contains metadata not required in the fact table.
    cas_columns = [
        "month",
        "food_cpi_index",
        "food_cpi_monthly_change_pct",
        "food_cpi_yearly_change_pct",
        "classification_id",
        "observation_status"
    ]

    result = result.merge(
        cas[cas_columns],
        on="month",
        how="left",
        validate="many_to_one"
    )

    result["year"] = result["month"].dt.year

    result = result.merge(
        official[["year", "official_fx_lbp_per_usd"]],
        on="year",
        how="left",
        validate="many_to_one"
    )

    result["fx_unofficial_to_official_ratio"] = (
        result["unofficial_fx_lbp_per_usd"]
        / result["official_fx_lbp_per_usd"]
    )

    if len(result) != len(wfp):
        raise ValueError("Integration changed WFP row count")

    if result.duplicated(grain).any():
        raise ValueError("Integration created duplicate keys")

    result = result.sort_values(grain).reset_index(drop=True)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    result.to_parquet(output_path, index=False)

    return result
