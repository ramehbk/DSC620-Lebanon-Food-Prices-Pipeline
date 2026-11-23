
import pandas as pd
import numpy as np

GRAIN = ["month", "market_id", "commodity_id"]

def run_quality_tests(df):
    results = []

    def check(name, condition, details=""):
        results.append({
            "test": name,
            "status": "PASS" if condition else "FAIL",
            "details": details
        })

    check("Expected record count", len(df) == 6935,
          f"Actual: {len(df)}")

    check("Unique fact grain",
          not df.duplicated(GRAIN).any())

    check("No missing grain keys",
          df[GRAIN].notna().all().all())

    check("Monthly date normalization",
          (df["month"].dt.day == 1).all())

    check("WFP prices positive",
          (df["price"] > 0).all())

    check("Standardized LBP prices positive",
          (df["price_standard_lbp"] > 0).all())

    check("Package quantities positive",
          (df["package_quantity"] > 0).all())

    check("Valid standardized units",
          df["standard_unit"].isin(["kg", "liter"]).all())

    check("All records retail and actual",
          (df["pricetype"].eq("Retail") &
           df["priceflag"].eq("actual")).all())

    check("Currency is LBP",
          df["currency"].eq("LBP").all())

    check("Unofficial FX positive and complete",
          df["unofficial_fx_lbp_per_usd"].notna().all() and
          (df["unofficial_fx_lbp_per_usd"] > 0).all())

    expected_usd = (
        df["price_standard_lbp"] /
        df["unofficial_fx_lbp_per_usd"]
    )

    check("USD conversion mathematically correct",
          np.allclose(
              df["price_standard_usd_unofficial"],
              expected_usd,
              rtol=1e-9,
              atol=1e-9
          ))

    check("CPI missing only in May 2020",
          set(
              df.loc[
                  df["food_cpi_index"].isna(),
                  "month"
              ].dt.strftime("%Y-%m")
          ) == {"2020-05"})

    check("CPI missing count equals 63",
          df["food_cpi_index"].isna().sum() == 63)

    check("Observed CPI values positive",
          (df["food_cpi_index"].dropna() > 0).all())

    check("Official FX missing only in 2026",
          set(
              df.loc[
                  df["official_fx_lbp_per_usd"].isna(),
                  "year"
              ]
          ) == {2026})

    check("Official FX missing count equals 320",
          df["official_fx_lbp_per_usd"].isna().sum() == 320)

    check("Observed official FX positive",
          (df["official_fx_lbp_per_usd"].dropna() > 0).all())

    expected_ratio = (
        df["unofficial_fx_lbp_per_usd"] /
        df["official_fx_lbp_per_usd"]
    )

    check("Official/unofficial FX ratio correct",
          np.allclose(
              df["fx_unofficial_to_official_ratio"],
              expected_ratio,
              equal_nan=True,
              rtol=1e-9,
              atol=1e-9
          ))

    check("Expected monthly coverage",
          df["month"].min() == pd.Timestamp("2019-01-01")
          and df["month"].max() == pd.Timestamp("2026-08-01")
          and df["month"].nunique() == 92)

    check("Seven commodity variants",
          df["commodity_id"].nunique() == 7)

    check("27 distinct WFP markets",
          df["market_id"].nunique() == 27)

    return pd.DataFrame(results)
