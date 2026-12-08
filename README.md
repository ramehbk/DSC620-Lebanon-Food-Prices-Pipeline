# Lebanon Food Prices and Economic Indicators Pipeline

**Course:** DSC620 — Data Pipelines  
**Student:** Rameh Bou Kalfouni  
**Student ID:** 202200868  
**Instructor:** Dr. Ahmad Audi  
**University:** Lebanese American University  
**Program:** MSc Data Science  
**Project type:** Individual  
**Geographic scope:** Lebanon  
**Observation period:** January 2019–August 2026  

## 1. Project Overview

This project implements a reproducible data engineering pipeline to analyze staple food prices in Lebanon alongside exchange rates and food inflation.

The main objective is to understand how standardized food prices have changed over time and how these changes relate to economic indicators, while accounting for differences in data availability and market coverage.

The pipeline uses preserved raw source files, validates their integrity, transforms observations into consistent units, integrates economic indicators, runs automated quality checks, loads a DuckDB star schema, and supports an interactive Dash dashboard.

The intended users include researchers, economic analysts, humanitarian organizations, and individuals interested in monitoring food prices in Lebanon.

## 2. Data Sources

| Source | Dataset | Frequency |
|---|---|---|
| World Food Programme (WFP) | Lebanon retail food prices | Monthly |
| World Bank / HDX | Lebanon unofficial exchange rates | Monthly |
| Central Administration of Statistics (CAS) | Lebanon Food CPI | Monthly |
| World Bank API | Official exchange rate, PA.NUS.FCRF | Annual |

### Source websites

- WFP / HDX: https://data.humdata.org/
- Lebanon real-time prices: https://data.humdata.org/dataset/lebanon-real-time-prices
- CAS CPI: https://www.cas.gov.lb/economic-statistics/cpi/
- World Bank API: https://api.worldbank.org/
- World Bank official exchange rate: https://data.worldbank.org/indicator/PA.NUS.FCRF

The original downloaded files are preserved in `data/raw/`, together with SHA-256 manifests.

Preserving the original source files allows the pipeline to be reproduced using the same input data without depending on the availability of external services during execution.

## 3. ETL Architecture

```text
Raw source files + SHA-256 manifests
                  |
                  v
       Raw integrity validation
                  |
                  v
      Classification and quarantine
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

### 3.1 Extraction and raw validation

The project uses data originally obtained from downloadable datasets, archived source responses, and API endpoints.

The downloaded source files are preserved with their associated manifests to support reproducibility and traceability.

The raw validation stage performs 23 integrity checks before transformation begins.

The default pipeline execution uses these preserved source files rather than downloading new versions from external services.

### 3.2 Transformations

- WFP observations are restricted to selected staple foods, actual retail prices, and valid positive LBP prices.
- Package prices are standardized to LBP per kilogram or liter.
- Dates are standardized to observation months.
- Monthly unofficial exchange rates are selected from the national Market Average series.
- CAS Food CPI observations are extracted from archived monthly responses and the bootstrap dataset.
- The annual World Bank official exchange rate is preserved at annual frequency.
- Standardized LBP prices are converted into indicative USD equivalents using the monthly unofficial exchange rate.

The currency conversion is calculated as:

```text
Unofficial USD price = Standardized LBP price / Monthly unofficial FX rate
```

The converted USD prices are analytical estimates rather than directly observed USD retail transactions.

### 3.3 Integration

The fact-table grain is one observation per:

```text
month + market_id + commodity_id
```

Monthly unofficial exchange rates and CAS Food CPI are joined by month.

Official exchange rates are joined by calendar year.

The WFP food-price observations form the base dataset. Left joins preserve the selected food-price observations even when an economic indicator is unavailable.

Missing observations are preserved rather than silently imputed.

## 4. Data Quality

The integrated dataset contains:

| Metric | Value |
|---|---:|
| Integrated records | 6,935 |
| Integrated columns | 30 |
| WFP observation months | 92 |
| Markets | 27 |
| Commodity variants | 7 |
| Data sources | 4 |

### 4.1 Automated validation

| Validation layer | Passed | Total |
|---|---:|---:|
| Raw source integrity checks | 23 | 23 |
| Integrated data quality checks | 22 | 22 |
| Warehouse quality checks | 20 | 20 |
| Total pipeline quality checks | 65 | 65 |
| Automated pytest tests | 20 | 20 |
| Recorded dashboard HTTP smoke checks | 6 | 6 |

The validation process checks source integrity, business-key uniqueness, valid prices, date consistency, currency conversions, missing values, and warehouse consistency.

Automated tests also introduce selected invalid inputs to verify that the pipeline detects expected failure conditions.

### 4.2 Data coverage and missing values

Important coverage notes:

- May 2020 CAS Food CPI is missing. The integrated dataset preserves 63 affected rows with null CPI.
- The official annual exchange rate for 2026 is unavailable in the preserved source extract. A total of 320 integrated rows retain null official FX.
- WFP market coverage changes over time, particularly from 2024 onward.
- Commodity variants have different observation periods.
- Missing economic indicators are not interpolated or carried forward.

### 4.3 Quarantine and row reconciliation

The pipeline separates invalid WFP records from observations outside the defined study scope.

Invalid in-scope records are stored in:

`data/processed/wfp_quarantine.parquet`

Each quarantined record includes its source-row number and rejection reason.

Business-scope exclusions are stored separately in:

`data/processed/wfp_scope_exclusions.parquet`

| Classification | Records |
|---|---:|
| Raw WFP records | 40,702 |
| Loaded observations | 6,935 |
| Quarantined invalid records | 0 |
| Outside analysis scope | 33,767 |
| Unaccounted records | 0 |

All 40,702 raw WFP records reconcile:

```text
40,702 = 6,935 + 33,767 + 0
```

The DuckDB warehouse also includes a `wfp_quarantine` table.

Synthetic invalid-record tests verify that quarantine works even though no invalid in-scope records were found in the current source dataset.

## 5. DuckDB Star Schema

The analytical warehouse uses a dimensional star schema consisting of one fact table and three dimension tables.

### 5.1 Dimension tables

| Table | Records | Description |
|---|---:|---|
| `dim_date` | 92 | Observation months and time attributes |
| `dim_market` | 27 | Market identifiers and descriptive attributes |
| `dim_commodity` | 7 | Commodity variants and standardized units |

### 5.2 Fact table

| Table | Records |
|---|---:|
| `fact_food_prices` | 6,935 |

The fact table stores standardized food prices and their associated economic indicators.

The warehouse enforces primary keys, foreign keys, and a unique business grain.

### 5.3 Schema overview

```text
                 dim_date
                     |
                     |
dim_market ---- fact_food_prices ---- dim_commodity
```

### 5.4 Analytical views

The warehouse provides five reusable analytical SQL views:

- `vw_food_prices_detail`
- `vw_monthly_commodity_prices`
- `vw_market_commodity_prices`
- `vw_monthly_macro_indicators`
- `vw_yearly_coverage`

These views support analytical queries and dashboard visualizations without requiring repeated transformation logic.

## 6. Project Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml
├── data/
│   ├── raw/
│   ├── staging/
│   └── processed/
├── src/
│   ├── extract/
│   ├── transform/
│   ├── quality/
│   └── warehouse/
├── dashboard/
│   ├── app.py
│   └── assets/
├── tests/
├── reports/
│   ├── evidence/
│   ├── figures/
│   ├── Final_Report.pdf
│   ├── DSC620_Final_Presentation.pdf
│   └── DSC620_Final_Presentation.pptx
├── run_pipeline.py
├── requirements.txt
└── README.md
```

Additional supporting documents and generated evidence are retained in the repository.

## 7. Reproducing the Pipeline

Run the following commands from the project root.

### 7.1 Clone the repository

```bash
git clone https://github.com/ramehbk/DSC620-Lebanon-Food-Prices-Pipeline.git
cd DSC620-Lebanon-Food-Prices-Pipeline
```

Repository access is required while the repository remains private.

### 7.2 Create a virtual environment

```bash
python3 -m venv .venv
```

Activate the environment on macOS or Linux:

```bash
source .venv/bin/activate
```

On Windows:

```powershell
.venv\Scripts\activate
```

### 7.3 Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 7.4 Execute the ETL pipeline

```bash
python run_pipeline.py
```

The pipeline validates the preserved raw files, classifies WFP records, transforms all four sources, integrates the data, executes quality checks, and builds the DuckDB warehouse.

Main outputs:

- `data/processed/pipeline_integrated.parquet`
- `data/processed/pipeline_warehouse.duckdb`
- `data/processed/wfp_quarantine.parquet`
- `data/processed/wfp_scope_exclusions.parquet`
- `reports/evidence/pipeline_execution_report.json`

### 7.5 Run automated tests

```bash
python -m pytest tests -v
```

Expected result for the validated project version:

```text
20 passed
```

### 7.6 Launch the dashboard

```bash
python dashboard/app.py
```

Open the dashboard in your browser:

http://127.0.0.1:8060/

The dashboard reads:

`data/processed/pipeline_warehouse.duckdb`

Keep the terminal running while using the dashboard. Press `Ctrl+C` to stop the local server.

## 8. Interactive Dashboard

The interactive Dash dashboard provides:

- Summary KPI indicators.
- Commodity and market filters.
- LBP and unofficial-USD price views.
- Monthly food-price trends.
- Monthly market coverage.
- Official and unofficial exchange-rate comparisons.
- CAS Food Consumer Price Index trends.
- Annual market coverage analysis.

The dashboard uses DuckDB analytical views and Plotly visualizations.

The application also displays notes about missing economic indicators, standardized units, and changing market coverage.

The dashboard was successfully launched and visually checked on a local macOS environment.

## 9. Results and Findings

### 9.1 Latest available food-price observations

The following table presents average standardized prices for August 2026.

| Commodity | Unit | Average LBP | Unofficial USD |
|---|---|---:|---:|
| Bread (pita) | kg | 105,658.36 | 1.1805 |
| Lentils | kg | 174,940.46 | 1.9545 |
| Oil (sunflower) | liter | 205,367.18 | 2.2945 |
| Rice (imported, Egyptian) | kg | 107,568.38 | 1.2018 |
| Sugar (white) | kg | 83,817.58 | 0.9365 |

These values are simple averages across available markets rather than population-weighted national prices.

### 9.2 Exchange-rate trends

The monthly unofficial exchange rate ranged from 1,515.00 to 98,264.52 LBP/USD during the observation period.

The substantial depreciation of the Lebanese pound illustrates the importance of examining nominal LBP prices separately from unofficial-USD equivalents.

### 9.3 Market coverage

| Year | Observations | Markets |
|---|---:|---:|
| 2019 | 770 | 26 |
| 2020 | 771 | 26 |
| 2021 | 1,495 | 24 |
| 2022 | 1,706 | 26 |
| 2023 | 913 | 27 |
| 2024 | 480 | 8 |
| 2025 | 480 | 8 |
| 2026 | 320 | 8 |

The reduction from 27 markets in 2023 to eight markets in 2024 represents an important limitation when comparing average prices across years.

The results describe observed trends and do not establish causal relationships between exchange rates, inflation, and food prices.

## 10. Submission Evidence

Supporting evidence is stored under `reports/evidence/`, including:

- Pipeline execution report.
- Raw source validation results.
- Integration and warehouse quality reports.
- Pytest XML and JSON summaries.
- Dashboard smoke-test results.
- Actual data record previews.
- Readable HTML evidence tables.
- Row reconciliation and quarantine evidence.

Analytical figures are stored under:

`reports/figures/`

### Latest local execution results

The pipeline and automated tests were successfully executed on macOS on December 8, 2026.

| Metric | Result |
|---|---|
| Pipeline status | PASS |
| Raw source integrity | 23/23 passed |
| Integration quality | 22/22 passed |
| Warehouse quality | 20/20 passed |
| Total pipeline quality checks | 65/65 passed |
| Automated tests | 20/20 passed |
| Integrated records | 6,935 |
| Integrated columns | 30 |
| Pipeline execution time | 1.89 seconds |
| Automated test execution time | 0.97 seconds |
| Dashboard startup | Successful |

Execution times are specific to the recorded local environment and may differ on other systems.

## 11. Reproducibility

Raw files are preserved without modification, with SHA-256 integrity checks.

Transformation logic is implemented in reusable Python modules, and automated tests verify expected outputs and detect selected failure conditions.

The pipeline can be rerun from the stored raw inputs using:

```bash
python run_pipeline.py
```

The integrated dataset has been compared against the validated reference output across all 6,935 rows and 30 columns.

The warehouse enforces a unique business grain to prevent duplicate observations.

The preserved raw inputs allow consistent rebuilding without requiring access to external data services during the default execution.

## 12. Bonus Extension — Continuous Integration

As an extension beyond the core project scope, GitHub Actions is used to automate pipeline validation.

The workflow is defined in:

`.github/workflows/ci.yml`

The workflow:

1. Checks out the repository.
2. Configures the Python environment.
3. Installs the required dependencies.
4. Executes the data pipeline.
5. Runs the automated pytest suite.
6. Uploads validation evidence.

The workflow runs automatically on pushes to the main branch and pull requests and supports manual execution.

Four consecutive successful workflow runs were verified:

| Commit | Execution time | Status |
|---|---:|---|
| `e268066` | 41 seconds | Passed |
| `0a76376` | 35 seconds | Passed |
| `7249295` | 35 seconds | Passed |
| `964d022` | 38 seconds | Passed |

These recorded runs demonstrate that the pipeline and automated validation can execute in a GitHub-hosted environment.

Subsequent workflow results are available in the repository's Actions tab.

[View GitHub Actions](https://github.com/ramehbk/DSC620-Lebanon-Food-Prices-Pipeline/actions)

## 13. Limitations and Future Work

### Limitations

- Exchange-rate sources use different methodologies and frequencies.
- Annual official FX values are not monthly measurements.
- The WFP dataset has changing market coverage.
- Commodity variants and package sizes must be interpreted carefully.
- Missing CAS CPI observations are not imputed.
- Simple market averages are not population-weighted.
- Observational trends do not establish causality.
- The default pipeline rebuilds from preserved raw inputs rather than automatically retrieving fresh source data.
- The recorded validation supports reproducibility, but strict equality across every warehouse table between consecutive runs has not been independently established.

### Future work

Potential extensions include:

- Automated scheduled source extraction.
- Incremental data ingestion.
- Source-specific retry and failure-recovery mechanisms.
- Automated data freshness monitoring.
- Expanded commodity and geographic coverage.
- Additional warehouse-level idempotency tests.
- More detailed market-level comparisons.

## 14. AI-Assisted Development Disclosure

ChatGPT was used to assist with code development, debugging, automated test design, documentation, and report preparation.

The student executed the pipeline, reviewed the data transformations, verified the execution results, tested the dashboard, and reviewed the generated project documentation.

Reported numerical results are based on the project datasets and recorded execution evidence.

## 15. Final Submission

The following files represent the official final project deliverables.

| Deliverable | File |
|---|---|
| Final technical report | [Final Report (PDF)](reports/FInal_Report.pdf) |
| Final presentation | [Presentation (PDF)](reports/DSC620_Final_Presentation.pdf) |
| Editable presentation | [Presentation (PowerPoint)](reports/DSC620_Final_Presentation.pptx) |

Earlier technical report versions are retained as supporting project documentation. `reports/Final_Report.pdf` is the official final report for submission.

### Final Validation Summary

- Data sources: 4
- Raw WFP records: 40,702
- Loaded observations: 6,935
- Out-of-scope records: 33,767
- Quarantined records: 0
- Unaccounted records: 0
- Integrated columns: 30
- Observation months: 92
- Markets: 27
- Commodity variants: 7
- Pipeline quality checks: 65/65 passed
- Automated tests: 20/20 passed
- Recorded dashboard smoke checks: 6/6 passed
- DuckDB warehouse: Successfully built
- Interactive dashboard: Successfully launched and visually checked
- Bonus extension: GitHub Actions continuous integration

---

**Rameh Bou Kalfouni**  
Student ID: 202200868  
MSc Data Science  
Lebanese American University  
DSC620 — Data Pipelines  
Fall 2026
