# DSC620 — Final Technical Report

## Lebanon Food Prices and Economic Indicators Pipeline

**Student ID:** 202200868  
**Project type:** Individual  
**Course:** DSC620 — Data Pipelines  
**Report date:** November 23, 2026

---

## 1. Executive Summary

This project develops an end-to-end data engineering pipeline for analyzing staple food prices in Lebanon alongside exchange rates and food inflation.

Four datasets are integrated: World Food Programme retail prices, unofficial exchange rates, Central Administration of Statistics Food CPI, and World Bank official exchange rates.

The final integrated dataset contains **6,935 observations across 30 columns**, representing 92 observation months, 27 markets, and seven commodity variants.

The implementation includes immutable raw source files, SHA-256 integrity validation, reusable Python transformations, automated data quality checks, a DuckDB star schema, analytical SQL views, and an interactive Dash dashboard.

The pipeline and its automated tests passed the recorded validation checks.

## 2. Project Objectives

The objectives are to:

1. Collect and preserve food price and economic indicator data from multiple sources.
2. Standardize food prices across package sizes and units.
3. Integrate monthly and annual datasets without changing their underlying temporal meaning.
4. Enforce data quality and reproducibility.
5. Design a dimensional warehouse for efficient analytical queries.
6. Visualize price movements, exchange rates, food inflation, and data coverage.

## 3. Data Sources

### 3.1 World Food Programme food prices

The WFP dataset contains market-level food price observations. Seven commodity variants are selected, with valid actual retail prices in Lebanese pounds.

Package sizes are converted to standard units of kilograms or liters.

### 3.2 Unofficial exchange rates

Monthly unofficial exchange rates are taken from the national Market Average series of the Lebanon real-time prices dataset.

These values support a secondary price measure expressed in unofficial US dollars.

### 3.3 Central Administration of Statistics Food CPI

Food CPI observations are obtained from official CAS historical responses and its CPI bootstrap dataset.

The Food and Non-Alcoholic Beverages category is selected. Missing observations are preserved rather than imputed.

### 3.4 World Bank official exchange rates

The World Bank indicator `PA.NUS.FCRF` provides annual official exchange rates.

These annual values are joined by year and are not treated as independent monthly observations.

## 4. Pipeline Architecture

The pipeline follows the sequence:

**Raw files → Integrity validation → WFP quarantine classification → Source transformations → Staging → Integration → Quality testing → DuckDB warehouse → Analytical views → Dashboard**

The main execution command is:

`python run_pipeline.py`

The pipeline is implemented using reusable Python modules and produces an execution report.

### 4.1 Raw data preservation

Original downloaded files are stored under `data/raw/` with SHA-256 manifests.

A total of **23 raw-file integrity checks** passed during the recorded pipeline execution.

### 4.2 Transformation and integration

The integration grain is:

**Month × Market × Commodity variant**

Monthly unofficial exchange rates and Food CPI are joined by month. Official exchange rates are joined by year.

All 6,935 WFP observations are retained.

The resulting dataset contains 30 columns.

### 4.3 Data quality

Validation covers source integrity, business-grain uniqueness, valid prices, standardization, exchange-rate conversions, missing-value rules, and warehouse integrity.

The recorded execution passed:

- 23 raw integrity checks
- 22 integrated data quality checks
- 20 warehouse quality checks
- 20 automated pytest tests
- 6 dashboard HTTP smoke checks


### 4.4 Quarantine and row reconciliation

The pipeline separates invalid records from observations excluded
by the defined business scope. Invalid in-scope WFP records are
stored in `data/processed/wfp_quarantine.parquet`, retaining the
source-row number and rejection reason. Out-of-scope observations
are recorded separately in
`data/processed/wfp_scope_exclusions.parquet`.

| WFP record classification | Count |
| --- | ---: |
| Raw source observations | 40,702 |
| Retained for analysis | 6,935 |
| Quarantined as invalid | 0 |
| Excluded by business scope | 33,767 |

The counts reconcile exactly:
40,702 = 6,935 + 0 + 33,767.

The zero quarantine count reflects the current source data, not
an absence of validation. Permanent synthetic-data tests verify
that malformed dates, missing or non-positive prices, missing
market identifiers, and invalid commodity identifiers are
classified correctly. Scope exclusions are not misreported as
data-quality failures.

## 5. Dimensional Data Warehouse

The warehouse is implemented in DuckDB.

### Dimensions

- `dim_date`: 92 records
- `dim_market`: 27 records
- `dim_commodity`: 7 records

### Fact table

- `fact_food_prices`: 6,935 records

The schema uses primary keys, foreign keys, and a unique business grain.

The warehouse also contains a `wfp_quarantine` table with rejection metadata. It currently has zero rows. Five analytical views support the dashboard and reporting queries.

## 6. Analytical Results

### 6.1 Yearly observation coverage

| Year | Observations | Markets | Commodities |
| --- | --- | --- | --- |
| 2019 | 770 | 26 | 3 |
| 2020 | 771 | 26 | 3 |
| 2021 | 1495 | 24 | 6 |
| 2022 | 1706 | 26 | 7 |
| 2023 | 913 | 27 | 5 |
| 2024 | 480 | 8 | 5 |
| 2025 | 480 | 8 | 5 |
| 2026 | 320 | 8 | 5 |

Market coverage varies over time. In particular, the number of markets decreases from 27 in 2023 to eight in 2024.

Therefore, changes in unadjusted averages may partly reflect changing market composition.

### 6.2 Commodity coverage

| Commodity | Unit | Records | Markets |
| --- | --- | --- | --- |
| Oil (sunflower) | liter | 1403 | 27 |
| Lentils (red) | kg | 1102 | 26 |
| Lentils (green) | kg | 1075 | 26 |
| Sugar (white) | kg | 961 | 27 |
| Rice (imported, Egyptian) | kg | 948 | 27 |
| Bread (pita) | kg | 929 | 27 |
| Lentils | kg | 517 | 27 |

Commodity variants have different observation periods. Consequently, comparisons across all seven variants must account for unequal time coverage.

### 6.3 Unofficial exchange rates

The observed unofficial exchange-rate range is:

- Minimum: **1,515.00 LBP/USD**
- Maximum: **98,264.52 LBP/USD**

The dataset covers January 2019 through August 2026.

These are observed minimum and maximum values, not a causal estimate of the relationship between exchange rates and food prices.

### 6.4 Food CPI coverage

Across the 92 WFP observation months:

- Months with Food CPI: **91**
- Months without Food CPI: **1**

The missing month is May 2020.

### 6.5 Latest available food-price snapshot

The latest food-price observations are from August 2026.

Prices below are simple averages across the available market observations for each commodity.

| Commodity | Standard unit | Average LBP | Average unofficial USD |
| --- | --- | --- | --- |
| Bread (pita) | kg | 105,658.36 | 1.1805 |
| Lentils | kg | 174,940.46 | 1.9545 |
| Oil (sunflower) | liter | 205,367.18 | 2.2945 |
| Rice (imported, Egyptian) | kg | 107,568.38 | 1.2018 |
| Sugar (white) | kg | 83,817.58 | 0.9365 |

These averages describe the observed markets and should not be interpreted as population-weighted national prices.

### 6.6 Missing economic indicators

- Integrated rows missing Food CPI: **63**
- Integrated rows missing official FX: **320**

The missing Food CPI observations correspond to May 2020. The missing official FX values correspond to 2026.

No unsupported values were inserted to fill these gaps.

## 7. Dashboard

The Dash application provides interactive commodity and market filters, price views in Lebanese pounds and unofficial US dollars, economic indicator visualizations, and coverage analysis.

The dashboard reads from the DuckDB warehouse produced by the automated pipeline.

Its recorded HTTP smoke test passed six checks, including application startup, layout availability, interactive components, and callback registration.

## 8. Testing and Reproducibility

The project includes automated tests for normal operation, selected failure conditions, quarantine classification, business-scope exclusions, and row reconciliation.

Examples include detecting:

- Duplicate business keys
- Invalid or negative prices
- Missing exchange rates
- Incorrect currency conversions
- Unexpected missing CPI values
- Modified raw files that fail SHA-256 verification
- Missing raw manifests
- Corrupted warehouse data

The complete pytest suite passed **20 of 20 tests**.

The integrated pipeline output was compared with the validated reference dataset and matched across all 6,935 records and 30 columns.

### Reproduction commands

Install dependencies:

`python -m pip install -r requirements.txt`

Run the pipeline:

`python run_pipeline.py`

Run the tests:

`python -m pytest tests -v`

Launch the dashboard:

`python dashboard/app.py`

## 9. Limitations

Several limitations should be considered when interpreting the data.

**Changing market coverage:** The number of observed markets changes substantially across years.

**Unequal commodity coverage:** Some commodity variants are unavailable in earlier or later periods.

**Different exchange-rate definitions:** Official and unofficial rates are produced using different methods and frequencies.

**Missing CPI observations:** May 2020 has no usable Food CPI observation in the collected CAS data.

**Annual official FX:** Official exchange-rate observations are annual and should not be interpreted as measured monthly values.

**Descriptive interpretation:** Observed associations between prices, CPI, and exchange rates do not establish causality.

## 10. Evidence and Deliverables

The project includes:

- Original raw source files and integrity manifests
- Source-specific transformation scripts
- Integrated Parquet datasets
- DuckDB star-schema database
- Analytical SQL views
- Automated quality tests and WFP quarantine validation
- Interactive Dash dashboard
- Pipeline execution report
- Pytest and dashboard smoke-test reports
- Actual record previews and HTML evidence tables

The main evidence directory is `reports/evidence/`.

## 11. Conclusion

This project demonstrates a reproducible data engineering workflow that integrates heterogeneous Lebanese food-price and economic datasets.

The main contribution is the validated pipeline and dimensional data model, rather than a claim of causal economic inference.

Automated tests, preserved raw inputs, explicit missing-value rules, and documented transformation logic make the resulting data suitable for transparent descriptive analysis and further investigation.

## 12. AI-Assisted Development Disclosure

Generative AI tools, including ChatGPT, were used to assist
with code development, debugging, test design, documentation,
and report preparation. The project implementation was
executed and evaluated using the collected datasets, with
pipeline outputs, data-quality results, and automated tests
checked through Google Colab.

AI-generated suggestions were reviewed and incorporated
into the project workflow. The reported dataset counts,
analytical results, and validation outcomes are based on
the executed pipeline rather than unverified AI outputs.
