"""End-to-end job behaviour, including raw-data protection."""

import json
from pathlib import Path

import pandas as pd
import pytest

from cleaning_agent.agent import CleaningOrchestrator, CleaningPipeline
from cleaning_agent.cleaning import StepRecord, StepResult
from cleaning_agent.config import AppConfig
from cleaning_agent.errors import (
    DataLoadError,
    DataValidationError,
    RawDataProtectionError,
    SchemaError,
)
from cleaning_agent.io import sha256_file

REAL_DATASET = Path(__file__).resolve().parents[1] / "data" / "raw" / "sales_dirty.csv"


def _raw_file(project: Path) -> Path:
    return project / "data" / "raw" / "sales_synthetic.csv"


def test_successful_run_writes_outputs(default_config: AppConfig, tmp_project: Path) -> None:
    result = CleaningOrchestrator(default_config, tmp_project).run(_raw_file(tmp_project))

    cleaned = pd.read_csv(result.cleaned_path)
    assert result.cleaned_path.parent == (tmp_project / "data" / "cleaned").resolve()
    assert len(cleaned) == 9
    assert cleaned.isna().sum().sum() == 0

    assert result.report.status == "success"
    assert result.report.raw_data_unchanged
    assert result.report.validation_before.rows_invalid > 0
    assert result.report.validation_after.rows_invalid == 0

    audit = json.loads(result.audit_json_path.read_text(encoding="utf-8"))
    assert audit["run_id"] == result.report.run_id
    assert [s["step"] for s in audit["steps"]][0] == "drop_missing_keys"
    assert "Raw data unchanged:** yes" in result.audit_md_path.read_text(encoding="utf-8")
    assert "Run " in result.log_path.read_text(encoding="utf-8")


def test_raw_dataset_hash_unchanged_after_pipeline(
    default_config: AppConfig, tmp_project: Path
) -> None:
    raw = _raw_file(tmp_project)
    before = sha256_file(raw)
    result = CleaningOrchestrator(default_config, tmp_project).run(raw)
    assert sha256_file(raw) == before
    assert result.report.input_sha256_before == before == result.report.input_sha256_after


@pytest.mark.skipif(not REAL_DATASET.exists(), reason="data/raw/sales_dirty.csv not present")
def test_real_raw_dataset_hash_unchanged_after_pipeline(
    make_config, tmp_path: Path
) -> None:
    """Runs on the real private dataset; outputs go to a temp folder, never the project."""
    config = make_config(paths={"raw_dir": str(REAL_DATASET.parent)})
    before = sha256_file(REAL_DATASET)
    result = CleaningOrchestrator(config, tmp_path).run(REAL_DATASET)
    assert sha256_file(REAL_DATASET) == before
    assert result.report.raw_data_unchanged
    assert result.cleaned_path.is_relative_to(tmp_path.resolve())
    assert result.report.profile_after.duplicate_rows == 0


def test_output_inside_raw_dir_is_refused(default_config: AppConfig, tmp_project: Path) -> None:
    raw = _raw_file(tmp_project)
    before = sha256_file(raw)
    with pytest.raises(RawDataProtectionError):
        CleaningOrchestrator(default_config, tmp_project).run(
            raw, output_path=tmp_project / "data" / "raw" / "cleaned.csv"
        )
    assert sorted(p.name for p in raw.parent.iterdir()) == ["sales_synthetic.csv"]
    assert sha256_file(raw) == before


def test_output_equal_to_input_is_refused(default_config: AppConfig, tmp_path: Path) -> None:
    # Input lives outside raw_dir, so only the equality guard can catch this.
    source = tmp_path / "elsewhere.csv"
    source.write_text("customer_id,customer_name,age,city,sales,quantity\n1,a,30,x,5,1\n")
    before = sha256_file(source)
    with pytest.raises(RawDataProtectionError):
        CleaningOrchestrator(default_config, tmp_path).run(source, output_path=source)
    assert sha256_file(source) == before


def test_missing_input_raises(default_config: AppConfig, tmp_project: Path) -> None:
    with pytest.raises(DataLoadError):
        CleaningOrchestrator(default_config, tmp_project).run(tmp_project / "nope.csv")


def test_missing_required_column_raises(default_config: AppConfig, tmp_project: Path) -> None:
    bad = tmp_project / "no_city.csv"
    bad.write_text("customer_id,customer_name,age,sales,quantity\n1,a,30,5,1\n")
    with pytest.raises(SchemaError, match="city"):
        CleaningOrchestrator(default_config, tmp_project).run(bad)


def test_strict_validation_failure_writes_no_output_but_audits(
    make_config, tmp_project: Path
) -> None:
    # An impossible rule that no cleaning step is allowed to fix.
    config = make_config(
        cleaning={"enforce_ranges": False, "outliers": {"enabled": False}},
        validation={"columns": {"sales": {"dtype": "float", "max": 10}}},
    )
    with pytest.raises(DataValidationError):
        CleaningOrchestrator(config, tmp_project).run(_raw_file(tmp_project))

    assert not (tmp_project / "data" / "cleaned").exists() or not any(
        (tmp_project / "data" / "cleaned").iterdir()
    )
    audits = list((tmp_project / "reports").glob("*/audit.json"))
    assert len(audits) == 1
    assert json.loads(audits[0].read_text(encoding="utf-8"))["status"] == "validation_failed"


def test_non_strict_mode_writes_output_despite_violations(
    make_config, tmp_project: Path
) -> None:
    config = make_config(
        cleaning={"enforce_ranges": False, "outliers": {"enabled": False}},
        validation={"strict": False, "columns": {"sales": {"dtype": "float", "max": 10}}},
    )
    result = CleaningOrchestrator(config, tmp_project).run(_raw_file(tmp_project))
    assert result.cleaned_path.exists()
    assert result.report.validation_after.rows_invalid > 0


def test_modification_of_input_during_run_is_detected(
    default_config: AppConfig, tmp_project: Path
) -> None:
    raw = _raw_file(tmp_project)

    def tamper(df: pd.DataFrame) -> StepResult:
        raw.write_text(raw.read_text() + "999,x,1,y,1,1\n")
        return StepResult(df, StepRecord(step="tamper", rows_before=len(df), rows_after=len(df)))

    orchestrator = CleaningOrchestrator(
        default_config, tmp_project, pipeline=CleaningPipeline([tamper])
    )
    with pytest.raises(RawDataProtectionError, match="changed during the run"):
        orchestrator.run(raw)

    audits = list((tmp_project / "reports").glob("*/audit.json"))
    report = json.loads(audits[0].read_text(encoding="utf-8"))
    assert report["status"] == "raw_data_modified"
    assert report["raw_data_unchanged"] is False
