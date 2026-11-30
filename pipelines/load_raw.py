"""
Extract & Load: land Quillmark source exports in the warehouse, untouched.

This is the "EL" in ELT. Files are loaded as-is into a `raw` schema — every
column as VARCHAR — plus load metadata. All cleaning, typing and business
logic happens later in dbt, where it is version-controlled and tested.

Why load everything as text?
    Source exports drift (new columns, odd formats). Typing at load time
    makes a pipeline brittle; typing in dbt staging makes the rules visible
    and testable.

Usage:
    python pipelines/load_raw.py --source data/raw --warehouse warehouse/quillmark.duckdb
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

import duckdb


def load(source: Path, warehouse: Path) -> None:
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(warehouse))
    con.execute("create schema if not exists raw")
    batch_ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

    files = sorted(source.glob("*/*.csv"))
    if not files:
        raise SystemExit(f"No CSV files under {source}/ — run the generator first.")

    for f in files:
        system, entity = f.parent.name, f.stem
        table = f"raw.{system}__{entity}"            # e.g. raw.platform__posts
        con.execute(f"""
            create or replace table {table} as
            select
                *,
                '{f.relative_to(source).as_posix()}' as _source_file,
                timestamptz '{batch_ts}'              as _loaded_at
            from read_csv(?, header = true, all_varchar = true)
        """, [str(f)])
        rows = con.execute(f"select count(*) from {table}").fetchone()[0]
        print(f"  loaded {table:<36} {rows:>9,} rows")

    con.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, default=Path("data/raw"))
    p.add_argument("--warehouse", type=Path, default=Path("warehouse/quillmark.duckdb"))
    a = p.parse_args()
    print(f"Loading {a.source}/ -> {a.warehouse}")
    load(a.source, a.warehouse)
