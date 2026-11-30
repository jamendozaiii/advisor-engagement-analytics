"""
Idempotency check for incremental models.

Re-runs fct_posts incrementally on top of a full build and asserts the table
is byte-for-byte equivalent (row count + content checksum). Catches the
classic incremental bugs: duplicates from a bad merge key, rows dropped by
a too-narrow lookback, or values that differ between full and incremental logic.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SQL = """
    select count(*), count(distinct post_id),
           sum(hash(post_id, review_decision, reviewed_at, published_at, impressions, clicks))
    from marts.fct_posts
"""


def snapshot():
    con = duckdb.connect(str(ROOT / "warehouse" / "quillmark.duckdb"), read_only=True)
    try:
        return con.execute(SQL).fetchone()
    finally:
        con.close()


def main() -> int:
    before = snapshot()
    subprocess.run(["dbt", "run", "--profiles-dir", ".", "--select", "fct_posts", "-q"],
                   cwd=ROOT / "transform", check=True)
    after = snapshot()
    print(f"full build : rows={before[0]:,} distinct={before[1]:,}")
    print(f"incremental: rows={after[0]:,} distinct={after[1]:,}")
    if before != after:
        print("FAILED — incremental run changed fct_posts")
        return 1
    print("OK — incremental run is idempotent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
