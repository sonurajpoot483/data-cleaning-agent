# Data Cleaning Agent

A modular, auditable data cleaning pipeline built with Python, Pandas and Pydantic.

The project provides a command-line interface (CLI) to clean datasets through configurable and independently testable cleaning operations.

**Data safety is a priority:** Original raw datasets are never modified. Every pipeline run verifies the input file's SHA256 hash before and after execution.

## Key Features

- Modular data cleaning architecture
- Command-line interface (CLI)
- Configurable cleaning rules using TOML
- Pydantic-based configuration validation
- Data profiling and validation
- Duplicate detection and removal
- Missing value handling
- Outlier handling
- Audit reports in JSON and Markdown
- Logging for pipeline execution
- SHA256 verification to protect original datasets
- Automated test suite using Pytest

## Project Architecture

```text
data-cleaning-agent/
│
├── app/
│   └── cli.py
│
├── config/
│   └── cleaning.toml
│
├── data/
│   ├── raw/
│   └── cleaned/
│
├── reports/
│
├── src/
│   └── cleaning_agent/
│       ├── agent/
│       ├── analysis/
│       ├── cleaning/
│       ├── validation/
│       ├── audit.py
│       ├── config.py
│       ├── errors.py
│       ├── io.py
│       └── logging_setup.py
│
├── tests/
├── main.py
├── pyproject.toml
├── uv.lock
└── README.md
```

## Requirements

- Python 3.13.1
- uv package manager
- Git

## Installation

Clone the repository:

```bash
git clone https://github.com/sonurajpoot483/data-cleaning-agent.git
cd data-cleaning-agent
```

Install dependencies:

```bash
uv sync
```

## Usage

Run the cleaning pipeline:

```bash
uv run python main.py clean data/raw/sales_dirty.csv
```

View available CLI options:

```bash
uv run python main.py clean --help
```

## Output

Each successful run generates:

| Output | Description |
|---|---|
| `data/cleaned/<name>_cleaned.csv` | Cleaned dataset |
| `reports/<run_id>/audit.md` | Human-readable audit report |
| `reports/<run_id>/audit.json` | Structured audit report |
| `reports/<run_id>/run.log` | Pipeline execution log |

## Data Safety

The project follows these safety principles:

- Original datasets inside `data/raw/` are read-only by design.
- Cleaned output is written to `data/cleaned/`.
- Output must never overwrite the raw input.
- SHA256 hashes are verified before and after pipeline execution.
- Raw datasets and generated reports are excluded from Git.

## Running Tests

Run the automated test suite:

```bash
uv run pytest
```

## Exit Codes

| Code | Meaning |
|---|---|
| `0` | Successful execution |
| `1` | Expected failure: input, configuration or validation |
| `2` | CLI usage error |
| `3` | Unexpected failure |

## Technology Stack

- Python
- Pandas
- NumPy
- Pydantic
- Scikit-learn
- Pytest
- uv
- TOML

## Project Structure

| Directory / File | Purpose |
|---|---|
| `main.py` | Application entry point |
| `app/` | User-facing CLI |
| `config/` | Cleaning configuration |
| `src/cleaning_agent/cleaning/` | Independent cleaning operations |
| `src/cleaning_agent/analysis/` | Data profiling |
| `src/cleaning_agent/validation/` | Row validation |
| `src/cleaning_agent/agent/` | Pipeline orchestration |
| `src/cleaning_agent/io.py` | File reading, hashing and guarded writing |
| `data/raw/` | Original datasets |
| `data/cleaned/` | Cleaned datasets |
| `reports/` | Audit reports and logs |
| `tests/` | Automated tests and synthetic fixtures |

## Current Status

The project includes a modular cleaning pipeline, CLI, audit reporting, data validation and automated tests.

**Note:** The orchestration layer coordinates the cleaning pipeline; it is not currently an LLM-based agent.

## Author

GitHub: [@sonurajpoot483](https://github.com/sonurajpoot483)
