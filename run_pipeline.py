
from pathlib import Path
from datetime import datetime, timezone
import importlib.util
import json
import time
import traceback

import pandas as pd


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data/raw"
STAGING = ROOT / "data/staging"
PROCESSED = ROOT / "data/processed"
EVIDENCE = ROOT / "reports/evidence"


def load_function(relative_path, function_name):
    path = ROOT / relative_path
    spec = importlib.util.spec_from_file_location(
        path.stem, path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, function_name)


def run_pipeline():
    STAGING.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)

    started = time.time()
    steps = []

    def execute(label, action):
        print(f"\n{'=' * 65}")
        print(label)
        print("=" * 65)

        step_started = time.time()
        result = action()

        duration = round(time.time() - step_started, 2)

        steps.append({
            "step": label,
            "status": "PASS",
            "duration_seconds": duration
        })

        print(f"PASS — {duration}s")
        return result

    report_path = EVIDENCE / "pipeline_execution_report.json"

    try:
        validate_raw = load_function(
            "src/extract/validate_raw.py",
            "validate_raw_directory"
        )

        raw_result = execute(
            "1. Validate immutable raw sources",
            lambda: validate_raw(RAW)
        )

        if not isinstance(raw_result, list):
            raise RuntimeError("Unexpected raw validation result type")

        raw_passed = sum(
            item.get("status") == "PASS"
            for item in raw_result
        )

        if len(raw_result) != 23 or raw_passed != 23:
            failures = [
                item for item in raw_result
                if item.get("status") != "PASS"
            ]
            raise RuntimeError(
                f"Raw validation failed: {raw_passed}/"
                f"{len(raw_result)} PASS; failures={failures}"
            )

        print(f"Raw source checks: {raw_passed}/23 PASS")

        transform_wfp = load_function(
            "src/transform/transform_wfp.py",
            "transform_wfp"
        )

        transform_fx = load_function(
            "src/transform/transform_unofficial_fx.py",
            "transform_unofficial_fx"
        )

        transform_cpi = load_function(
            "src/transform/transform_cas_cpi.py",
            "transform_cas_cpi"
        )

        transform_official = load_function(
            "src/transform/transform_official_fx.py",
            "transform_official_fx"
        )

        integrate = load_function(
            "src/transform/integrate_sources.py",
            "integrate_sources"
        )

        quality = load_function(
            "src/quality/integration_checks.py",
            "run_quality_tests"
        )

        build = load_function(
            "src/warehouse/build_warehouse.py",
            "build_warehouse"
        )

        warehouse_quality = load_function(
            "src/quality/warehouse_checks.py",
            "run_warehouse_checks"
        )

        wfp = STAGING / "pipeline_wfp.parquet"
        unofficial = STAGING / "pipeline_unofficial_fx.parquet"
        cpi = STAGING / "pipeline_cas_cpi.parquet"
        official = STAGING / "pipeline_official_fx.parquet"

        integrated = PROCESSED / "pipeline_integrated.parquet"
        database = PROCESSED / "pipeline_warehouse.duckdb"

        build_quarantine = load_function(
            "src/quality/wfp_quarantine.py",
            "build_wfp_quarantine"
        )

        quarantine_result = execute(
            "1B. Classify WFP records and build quarantine",
            lambda: build_quarantine(
                RAW / "wfp_food_prices_original.csv",
                PROCESSED
            )
        )

        if not quarantine_result["reconciled"]:
            raise RuntimeError("WFP row reconciliation failed")

        execute(
            "2. Transform WFP food prices",
            lambda: transform_wfp(
                RAW / "wfp_food_prices_original.csv",
                wfp
            )
        )

        execute(
            "3. Transform unofficial exchange rates",
            lambda: transform_fx(
                RAW / "world_bank_unofficial_fx_original.csv",
                unofficial
            )
        )

        execute(
            "4. Transform CAS food CPI",
            lambda: transform_cpi(RAW, cpi)
        )

        execute(
            "5. Transform World Bank official FX",
            lambda: transform_official(
                RAW / "world_bank_official_fx_2019_2026_original.json",
                official
            )
        )

        execute(
            "6. Integrate four sources",
            lambda: integrate(
                wfp, unofficial, cpi, official, integrated
            )
        )

        df = pd.read_parquet(integrated)

        integration_result = execute(
            "7. Run integration quality checks",
            lambda: quality(df)
        )

        if not isinstance(integration_result, pd.DataFrame):
            raise RuntimeError(
                "Unexpected integration quality result type"
            )

        if "status" not in integration_result.columns:
            raise RuntimeError(
                "Integration quality result missing status column"
            )

        integration_passed = int(
            integration_result["status"].eq("PASS").sum()
        )

        if (
            len(integration_result) != 22
            or integration_passed != 22
        ):
            failures = integration_result.loc[
                integration_result["status"] != "PASS"
            ].to_dict(orient="records")

            raise RuntimeError(
                f"Integration quality failed: "
                f"{integration_passed}/"
                f"{len(integration_result)} PASS; "
                f"failures={failures}"
            )

        print(
            f"Integration checks: "
            f"{integration_passed}/22 PASS"
        )

        execute(
            "8. Build DuckDB star schema",
            lambda: build(
                integrated,
                database,
                ROOT / "src/warehouse/analytical_views.sql"
            )
        )

        warehouse_result = execute(
            "9. Run warehouse SQL quality checks",
            lambda: warehouse_quality(
                database,
                ROOT / "src/warehouse/warehouse_quality_checks.sql",
                EVIDENCE / "pipeline_warehouse_quality.json"
            )
        )

        if not warehouse_result["overall_pass"]:
            raise RuntimeError(
                "Warehouse SQL quality checks failed"
            )

        report = {
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "overall_status": "PASS",
            "wfp_reconciliation": quarantine_result,
            "records": len(df),
            "columns": len(df.columns),
            "raw_checks_passed": raw_passed,
            "integration_checks_passed": integration_passed,
            "warehouse_checks_passed":
                warehouse_result["passed_checks"],
            "duration_seconds": round(
                time.time() - started, 2
            ),
            "steps": steps
        }

        report_path.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8"
        )

        print("\n" + "=" * 65)
        print("PIPELINE COMPLETE")
        print("=" * 65)
        print("Status: PASS")
        print("Records:", len(df))
        print("Columns:", len(df.columns))
        print(
            "Warehouse checks:",
            warehouse_result["passed_checks"]
        )
        print("Duration:", report["duration_seconds"], "s")
        print("Evidence:", report_path)

        return report

    except Exception as error:
        report = {
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "overall_status": "FAIL",
            "error": str(error),
            "traceback": traceback.format_exc(),
            "steps": steps
        }

        report_path.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8"
        )

        print("\nPIPELINE FAILED:", error)
        raise


if __name__ == "__main__":
    run_pipeline()
