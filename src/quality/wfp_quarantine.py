from pathlib import Path
import json
import pandas as pd

COMMODITIES = {384, 108, 549, 550, 184, 316, 349}

def build_wfp_quarantine(raw_path, output_dir):
    raw_path = Path(raw_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    raw = pd.read_csv(raw_path)
    dates = pd.to_datetime(raw["date"], errors="coerce")
    prices = pd.to_numeric(raw["price"], errors="coerce")
    commodity_ids = pd.to_numeric(
        raw["commodity_id"], errors="coerce"
    )

    scope = (
        dates.ge(pd.Timestamp("2019-01-01"))
        & commodity_ids.isin(COMMODITIES)
        & raw["priceflag"].eq("actual")
        & raw["pricetype"].eq("Retail")
        & raw["currency"].eq("LBP")
    )

    reasons = pd.Series("", index=raw.index, dtype="object")

    def add_reason(mask, label):
        nonlocal reasons
        reasons.loc[mask] = reasons.loc[mask].apply(
            lambda old: f"{old}; {label}" if old else label
        )

    add_reason(dates.isna(), "invalid_date")
    add_reason(prices.isna(), "missing_or_non_numeric_price")
    add_reason(prices.notna() & prices.le(0), "non_positive_price")
    add_reason(raw["market_id"].isna(), "missing_market_id")
    add_reason(commodity_ids.isna(), "invalid_commodity_id")

    invalid = reasons.ne("")

    # Apply business exclusions only where their values are valid.
    # Malformed dates and commodity IDs must not disappear as
    # ordinary out-of-scope observations.
    business_excluded = (
        (dates.notna() & dates.lt(pd.Timestamp("2019-01-01")))
        | (commodity_ids.notna() & ~commodity_ids.isin(COMMODITIES))
        | ~raw["priceflag"].eq("actual")
        | ~raw["pricetype"].eq("Retail")
        | ~raw["currency"].eq("LBP")
    )

    excluded_mask = business_excluded
    quarantine_mask = ~business_excluded & invalid
    valid_mask = ~business_excluded & ~invalid

    quarantine = raw.loc[quarantine_mask].copy()
    quarantine["source_row_number"] = quarantine.index + 2
    quarantine["rejection_reason"] = reasons.loc[
        quarantine_mask
    ].to_numpy()

    excluded = raw.loc[excluded_mask].copy()
    excluded["source_row_number"] = excluded.index + 2

    def scope_reasons(index):
        result = []
        if pd.isna(dates.loc[index]):
            result.append("invalid_date")
        elif dates.loc[index] < pd.Timestamp("2019-01-01"):
            result.append("before_2019")
        if commodity_ids.loc[index] not in COMMODITIES:
            result.append("commodity_outside_selection")
        if raw.at[index, "priceflag"] != "actual":
            result.append("not_actual")
        if raw.at[index, "pricetype"] != "Retail":
            result.append("not_retail")
        if raw.at[index, "currency"] != "LBP":
            result.append("not_lbp")
        return "; ".join(result)

    excluded["exclusion_reason"] = [
        scope_reasons(i) for i in excluded.index
    ]

    quarantine_path = output_dir / "wfp_quarantine.parquet"
    excluded_path = output_dir / "wfp_scope_exclusions.parquet"
    report_path = output_dir / "wfp_row_reconciliation.json"

    quarantine.to_parquet(quarantine_path, index=False)
    excluded.to_parquet(excluded_path, index=False)

    counts = {
        "source": "WFP Food Prices Lebanon",
        "raw_records": int(len(raw)),
        "loaded_records": int(valid_mask.sum()),
        "quarantined_records": int(quarantine_mask.sum()),
        "out_of_scope_records": int(excluded_mask.sum()),
    }

    counts["reconciled"] = (
        counts["raw_records"]
        == counts["loaded_records"]
        + counts["quarantined_records"]
        + counts["out_of_scope_records"]
    )

    if not counts["reconciled"]:
        raise AssertionError("WFP row counts do not reconcile")

    report_path.write_text(
        json.dumps(counts, indent=2),
        encoding="utf-8"
    )

    return counts
