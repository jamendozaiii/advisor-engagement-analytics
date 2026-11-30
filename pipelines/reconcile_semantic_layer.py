"""
Reconcile the dbt Semantic Layer against the governed metrics table.

Two consumers of the same definitions must return the same numbers:
  * marts.metrics_firm_monthly      (what the report site reads)
  * the MetricFlow semantic layer   (what BI tools / AI assistants would query)

Runs in CI. Fails the build if any quarterly value differs by more than
a rounding tolerance. This is the check that caught a real definitional
mismatch during development: the semantic layer first counted reviews by
*submission* date, while the dictionary says *decision* date.
"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
WAREHOUSE = ROOT / "warehouse" / "quillmark.duckdb"
TOLERANCE = 1e-6

CHECKS = {
    # semantic-layer metric : SQL against the governed table
    "seat_utilisation": "sum(active_advisors) / sum(contracted_seats)",
    "within_sla_rate": "sum(manual_reviews_within_sla) / sum(manual_reviews)",
    "engagement_rate": "sum(engagements) / sum(impressions)",
    "click_through_rate": "sum(clicks) / sum(impressions)",
    "posts_published": "sum(posts_published)",
}


def semantic_layer() -> dict[tuple[str, str], float]:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "mf.csv"
        subprocess.run(
            ["mf", "query", "--metrics", ",".join(CHECKS), "--group-by", "metric_time__quarter",
             "--csv", str(out), "--quiet"],
            cwd=ROOT / "transform", check=True,
            env={**os.environ, "DBT_PROFILES_DIR": str(ROOT / "transform")},
        )
        rows = list(csv.DictReader(out.open()))
    return {(r["metric_time__quarter"][:10], m): float(r[m]) for r in rows for m in CHECKS if r[m]}


def governed_table() -> dict[tuple[str, str], float]:
    con = duckdb.connect(str(WAREHOUSE), read_only=True)
    select = ", ".join(f"{sql} as {m}" for m, sql in CHECKS.items())
    rows = con.execute(f"""
        select strftime(date_trunc('quarter', month_start), '%Y-%m-%d') as q, {select}
        from marts.metrics_firm_monthly group by 1
    """).fetchall()
    return {(r[0], m): float(v) for r in rows for m, v in zip(CHECKS, r[1:]) if v is not None}


def main() -> int:
    sl, gt = semantic_layer(), governed_table()
    # The governed table covers the reporting window only. The semantic layer
    # also sees a handful of posts created in late September but published or
    # reviewed in October, after the window closed — expected, so compare
    # within the window.
    outside = sorted({q for q, _ in set(sl) - set(gt) if q})
    failures = [(k, sl.get(k), gt[k]) for k in sorted(gt)
                if sl.get(k) is None or abs(sl[k] - gt[k]) > TOLERANCE * max(1, abs(gt[k]))]
    print(f"Compared {len(gt)} quarter × metric values across {len(CHECKS)} metrics.")
    if outside:
        print(f"  (ignored quarters outside the reporting window: {', '.join(outside)})")
    for (q, m), a, b in failures:
        print(f"  MISMATCH {q} {m}: semantic layer={a} governed table={b}")
    print("OK — semantic layer matches the governed metrics table." if not failures else "FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
