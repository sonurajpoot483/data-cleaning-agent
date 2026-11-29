# Data Cleaning Agent

A modular, auditable data cleaning pipeline with a command-line interface.
Raw datasets are never modified: output can only go to `data/cleaned/` (or
another folder outside `data/raw/`), and every run verifies the input file's
SHA256 hash before and after.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.13.1 (pinned in `.python-version`).

```powershell
uv sync
```

## Usage

```powershell
uv run python main.py clean data/raw/sales_dirty.csv
uv run python main.py clean --help
```

Each run writes:

- `data/cleaned/<name>_cleaned.csv`: the cleaned data
- `reports/<run_id>/audit.md` and `audit.json`: what every step changed
- `reports/<run_id>/run.log`: the run's log

Exit codes: `0` success, `1` expected failure (bad input, config, validation),
`2` usage error, `3` unexpected failure.

## Tests

```powershell
uv run pytest
```

## Layout

| Path | Purpose |
|---|---|
| `main.py` | Thin entry point |
| `app/` | User-facing interfaces (CLI; Streamlit later) |
| `config/cleaning.toml` | Cleaning rules, validated by Pydantic |
| `src/cleaning_agent/cleaning/` | One pure, independently testable module per cleaning step |
| `src/cleaning_agent/analysis/` | Profiling |
| `src/cleaning_agent/validation/` | Pydantic row validation from column rules |
| `src/cleaning_agent/agent/` | Pipeline orchestration (not an LLM agent) |
| `src/cleaning_agent/io.py` | Reading, hashing and guarded writing |
| `data/raw/` | Original datasets: read-only by design, git-ignored |
| `data/cleaned/` | Output |
| `reports/` | Generated audit reports, git-ignored |
| `tests/` | Pytest suite with a synthetic fixture dataset |
