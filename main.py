"""Entry point. Delegates to the CLI in app/cli.py.

Usage:
    uv run python main.py clean data/raw/sales_dirty.csv
"""

import sys

from app.cli import main

if __name__ == "__main__":
    sys.exit(main())
