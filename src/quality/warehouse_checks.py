
from pathlib import Path
from datetime import datetime, timezone
import duckdb
import json
import re


def run_warehouse_checks(database_path, sql_path, report_path):
    database_path = Path(database_path)
    sql_path = Path(sql_path)
    report_path = Path(report_path)

    if not database_path.exists():
        raise FileNotFoundError(database_path)

    if not sql_path.exists():
        raise FileNotFoundError(sql_path)

    sql_text = sql_path.read_text(encoding="utf-8")

    # Each assertion has a descriptive SQL comment followed
    # by a SELECT statement returning one Boolean value.
    statements = [
        item.strip()
        for item in sql_text.split(";")
        if item.strip()
    ]

    results = []

    con = duckdb.connect(str(database_path), read_only=True)

    try:
        for number, statement in enumerate(statements, start=1):
            comments = re.findall(
                r"(?m)^\s*--\s*(.+)$",
                statement
            )

            description = (
                comments[-1]
                if comments
                else f"Warehouse quality check {number}"
            )

            try:
                rows = con.execute(statement).fetchall()

                # Require exactly one row containing a real
                # Boolean TRUE. NULL and numeric values fail.
                passed = (
                    len(rows) == 1
                    and len(rows[0]) == 1
                    and rows[0][0] is True
                )

                result = {
                    "check_number": number,
                    "description": description,
                    "passed": bool(passed),
                    "returned_value": (
                        str(rows[0][0])
                        if len(rows) == 1 and len(rows[0]) == 1
                        else "Unexpected result shape"
                    )
                }

            except Exception as error:
                result = {
                    "check_number": number,
                    "description": description,
                    "passed": False,
                    "error": str(error)
                }

            results.append(result)

    finally:
        con.close()

    passed_count = sum(item["passed"] for item in results)
    failed_count = len(results) - passed_count

    # The existing validated SQL file contains 20 checks.
    overall = len(results) == 20 and failed_count == 0

    report = {
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "database": str(database_path),
        "sql_file": str(sql_path),
        "total_checks": len(results),
        "passed_checks": passed_count,
        "failed_checks": failed_count,
        "overall_pass": bool(overall),
        "checks": results
    }

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    return report


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[2]

    report = run_warehouse_checks(
        project / "data/processed/lebanon_food_prices_candidate.duckdb",
        project / "src/warehouse/warehouse_quality_checks.sql",
        project / "reports/evidence/warehouse_candidate_quality_report.json"
    )

    for item in report["checks"]:
        status = "PASS" if item["passed"] else "FAIL"
        print(
            f"{status} [{item['check_number']:02d}] "
            f"{item['description']}"
        )

    print(
        f"\nRESULT: {report['passed_checks']}/"
        f"{report['total_checks']} PASS"
    )

    if not report["overall_pass"]:
        raise SystemExit("Warehouse quality checks failed")
