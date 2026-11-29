"""Dataset I/O and raw-data protection."""

from pathlib import Path

import pandas as pd
import pytest

from cleaning_agent.errors import DataLoadError, RawDataProtectionError
from cleaning_agent.io import (
    ensure_not_in_raw,
    read_dataset,
    sha256_file,
    write_cleaned,
)


def test_sha256_of_known_content(tmp_path: Path) -> None:
    f = tmp_path / "x.bin"
    f.write_bytes(b"abc")
    assert sha256_file(f) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_sha256_missing_file(tmp_path: Path) -> None:
    with pytest.raises(DataLoadError):
        sha256_file(tmp_path / "missing")


def test_read_csv(synthetic_csv: Path) -> None:
    df = read_dataset(synthetic_csv)
    assert len(df) == 11
    assert "customer_id" in df.columns


def test_read_missing_file(tmp_path: Path) -> None:
    with pytest.raises(DataLoadError, match="not found"):
        read_dataset(tmp_path / "missing.csv")


def test_read_unsupported_type(tmp_path: Path) -> None:
    f = tmp_path / "data.txt"
    f.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(DataLoadError, match="Unsupported"):
        read_dataset(f)


def test_read_header_only_csv_is_rejected(tmp_path: Path) -> None:
    f = tmp_path / "empty.csv"
    f.write_text("a,b\n", encoding="utf-8")
    with pytest.raises(DataLoadError, match="no rows"):
        read_dataset(f)


def test_read_excel_round_trip(tmp_path: Path) -> None:
    f = tmp_path / "data.xlsx"
    pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}).to_excel(f, index=False)
    df = read_dataset(f)
    assert df["a"].tolist() == [1, 2]


def test_write_inside_raw_is_refused(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    target = raw / "out.csv"
    with pytest.raises(RawDataProtectionError):
        write_cleaned(pd.DataFrame({"a": [1]}), target, raw)
    assert not target.exists()


def test_path_traversal_into_raw_is_refused(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    (tmp_path / "other").mkdir()
    raw.mkdir()
    sneaky = tmp_path / "other" / ".." / "raw" / "out.csv"
    with pytest.raises(RawDataProtectionError):
        ensure_not_in_raw(sneaky, raw)


def test_write_outside_raw_succeeds(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    out = tmp_path / "cleaned" / "out.csv"
    write_cleaned(pd.DataFrame({"a": [1, 2]}), out, raw)
    assert pd.read_csv(out)["a"].tolist() == [1, 2]
