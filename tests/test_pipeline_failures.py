
from pathlib import Path
from unittest.mock import patch
import importlib.util

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_pipeline():
    path = ROOT / "run_pipeline.py"
    spec = importlib.util.spec_from_file_location(
        "pipeline_failure_tests", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_raw_validation_failure_stops_pipeline(
    tmp_path, monkeypatch
):
    pipeline = load_pipeline()

    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    monkeypatch.setattr(
        pipeline, "RAW", tmp_path / "raw"
    )
    monkeypatch.setattr(
        pipeline, "STAGING", tmp_path / "staging"
    )
    monkeypatch.setattr(
        pipeline, "PROCESSED", tmp_path / "processed"
    )
    monkeypatch.setattr(
        pipeline, "EVIDENCE", tmp_path / "evidence"
    )

    def fake_validator(raw_dir):
        return [
            {
                "status": (
                    "HASH_MISMATCH" if i == 0 else "PASS"
                )
            }
            for i in range(23)
        ]

    with patch.object(
        pipeline,
        "load_function",
        return_value=fake_validator
    ):
        with pytest.raises(
            RuntimeError, match="Raw validation failed"
        ):
            pipeline.run_pipeline()

    report = (
        tmp_path / "evidence"
        / "pipeline_execution_report.json"
    )

    assert report.exists()
    assert '"overall_status": "FAIL"' in report.read_text()


def test_missing_raw_manifest_stops_pipeline(
    tmp_path, monkeypatch
):
    pipeline = load_pipeline()

    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    monkeypatch.setattr(
        pipeline, "RAW", tmp_path / "raw"
    )
    monkeypatch.setattr(
        pipeline, "STAGING", tmp_path / "staging"
    )
    monkeypatch.setattr(
        pipeline, "PROCESSED", tmp_path / "processed"
    )
    monkeypatch.setattr(
        pipeline, "EVIDENCE", tmp_path / "evidence"
    )

    def fake_validator(raw_dir):
        return [
            {"status": "PASS"}
            for _ in range(22)
        ]

    with patch.object(
        pipeline,
        "load_function",
        return_value=fake_validator
    ):
        with pytest.raises(
            RuntimeError, match="Raw validation failed"
        ):
            pipeline.run_pipeline()


def test_pipeline_success_report_contains_quality_counts():
    import json

    report_path = (
        ROOT / "reports/evidence"
        / "pipeline_execution_report.json"
    )

    report = json.loads(report_path.read_text())

    assert report["overall_status"] == "PASS"
    assert report["raw_checks_passed"] == 23
    assert report["integration_checks_passed"] == 22
    assert report["warehouse_checks_passed"] == 20
    assert len(report["steps"]) == 10

    reconciliation = report["wfp_reconciliation"]

    assert reconciliation["reconciled"] is True
    assert reconciliation["raw_records"] == 40702
    assert reconciliation["loaded_records"] == 6935
    assert reconciliation["quarantined_records"] == 0
    assert reconciliation["out_of_scope_records"] == 33767
