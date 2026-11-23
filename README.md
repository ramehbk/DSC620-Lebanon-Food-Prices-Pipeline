# Lebanon Food Prices and Economic Indicators Pipeline

**Course:** DSC620 — Data Pipelines  
**Student ID:** 202200868  
**Project type:** Individual  
**Geographic scope:** Lebanon  
**Observation period:** January 2019–August 2026 for the selected WFP data

## 1. Project Overview

This project implements a reproducible data engineering pipeline to analyze staple food prices in Lebanon alongside exchange rates and food inflation.

The pipeline extracts and validates raw source files, transforms observations into consistent units, integrates economic indicators, runs automated quality checks, loads a DuckDB star schema, and supports an interactive Dash dashboard.

## 2. Data Sources

| Source | Dataset | Frequency |
|---|---|---|
| World Food Programme (WFP) | Lebanon retail food prices | Monthly |
| World Bank / HDX | Lebanon unofficial exchange rates | Monthly |
| Central Administration of Statistics (CAS) | Lebanon Food CPI | Monthly |
| World Bank API | Official exchange rate, PA.NUS.FCRF | Annual |

Source websites:

- WFP / HDX: https://data.humdata.org/
- Lebanon real-time prices: https://data.humdata.org/dataset/lebanon-real-time-prices
- CAS CPI: https://www.cas.gov.lb/economic-statistics/cpi/
- World Bank API: https://api.worldbank.org/

The original downloaded files are preserved in `data/raw/`, together with SHA-256 manifests.

## 3. ETL Architecture

```text
Raw source files + SHA-256 manifests
                  |
                  v
       Raw integrity validation
                  |
                  v
       Source-specific transforms
                  |
                  v
      Standardized staging tables
                  |
                  v
       Monthly / yearly integration
                  |
                  v
       Automated quality checks
                  |
                  v
         DuckDB star schema
                  |
                  v
         Analytical SQL views
                  |
                  v
         Interactive Dash app
```

### Extraction and raw validation

The raw validation stage verifies 23 file manifests against their corresponding source files.

### Transformations

- WFP observations are restricted to selected staple foods, actual retail prices, and valid positive LBP prices.
- Package prices are standardized to LBP per kilogram or liter.
- Monthly unofficial exchange rates are selected from the national Market Average series.
- CAS Food CPI observations are extracted from archived monthly responses and the bootstrap dataset.
- The annual World Bank official exchange rate is preserved at annual frequency.

### Integration

The fact-table grain is one observation per:

`month + market_id + commodity_id`

Monthly unofficial exchange rates and CAS Food CPI are joined by month. Official exchange rates are joined by year.

Missing observations are preserved rather than silently imputed.

## 4. Data Quality

The integrated dataset contains:

- **6,935 records**
- **30 columns**
- **92 WFP observation months**
- **27 markets**
- **7 commodity variants**

Important coverage notes:

- May 2020 CAS Food CPI is missing; the integrated dataset preserves 63 affected rows with null CPI.
- The official annual exchange rate for 2026 is unavailable; 320 integrated rows retain null official FX.
- WFP market coverage changes over time, particularly from 2024 onward.

Automated verification includes:

- 23 raw manifest checks
- 22 integrated data quality checks
- 20 warehouse checks
- 16 pytest tests
- 6 dashboard HTTP smoke checks

## 5. DuckDB Star Schema

### Dimension tables

- `dim_date` — 92 records
- `dim_market` — 27 records
- `dim_commodity` — 7 records

### Fact table

- `fact_food_prices` — 6,935 records

The warehouse enforces primary keys, foreign keys, and a unique business grain.

### Analytical views

- `vw_food_prices_detail`
- `vw_monthly_commodity_prices`
- `vw_market_commodity_prices`
- `vw_monthly_macro_indicators`
- `vw_yearly_coverage`

## 6. Project Structure

```text
data/
  raw/
  staging/
  processed/
src/
  extract/
  transform/
  quality/
  warehouse/
dashboard/
  app.py
  assets/
tests/
reports/
  evidence/
  figures/
logs/
run_pipeline.py
requirements.txt
README.md
```

## 7. Reproducing the Pipeline

Run these commands from the project root.

### Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Execute the ETL pipeline

```bash
python run_pipeline.py
```

The pipeline validates raw files, transforms all four sources, integrates the data, executes quality checks, and builds the DuckDB warehouse.

Main outputs:

- `data/processed/pipeline_integrated.parquet`
- `data/processed/pipeline_warehouse.duckdb`
- `reports/evidence/pipeline_execution_report.json`

### Run automated tests

```bash
python -m pytest tests -v
```

### Launch the dashboard

```bash
python dashboard/app.py
```

The dashboard reads `data/processed/pipeline_warehouse.duckdb`.

## 8. Dashboard

The interactive Dash dashboard provides:

- Summary KPI indicators
- Commodity and market filters
- LBP and unofficial-USD price views
- Food price trends
- Economic indicator comparisons
- Geographic and temporal coverage analysis

The dashboard uses DuckDB analytical views and Plotly visualizations.

## 9. Submission Evidence

Supporting evidence is stored under `reports/evidence/`, including:

- Pipeline execution report
- Raw source validation results
- Integration and warehouse quality reports
- Pytest XML and JSON summaries
- Dashboard smoke-test results
- Actual data record previews
- Readable HTML evidence tables

## 10. Limitations

- Exchange rate sources use different methodologies and frequencies.
- Annual official FX values are not monthly measurements.
- The WFP dataset has changing market coverage.
- Commodity variants and package sizes must be interpreted carefully.
- Missing CAS CPI observations are not imputed.
- Observational trends do not establish causality.

## 11. Reproducibility

Raw files are preserved without modification, with SHA-256 integrity checks. Transformation logic is implemented in reusable Python modules, and automated tests verify expected outputs and detect selected failure conditions.

The pipeline can be rerun from the stored raw inputs using `python run_pipeline.py`.

## Quarantine and row reconciliation

The pipeline separates invalid WFP records from observations
outside the defined study scope. Invalid in-scope records are
stored in `data/processed/wfp_quarantine.parquet` with their
source-row number and rejection reason.

Business-scope exclusions are stored separately in
`data/processed/wfp_scope_exclusions.parquet`.

| Classification | Records |
| --- | ---: |
| Raw WFP records | 40,702 |
| Loaded observations | 6,935 |
| Quarantined invalid records | 0 |
| Outside analysis scope | 33,767 |

All 40,702 records reconcile. The DuckDB warehouse also includes
a `wfp_quarantine` table.

Synthetic invalid-record tests verify that quarantine works even
though no invalid in-scope records were found in the current
source dataset.

The full pipeline passes 65 quality checks, and the pytest suite
contains 20 automated tests.
