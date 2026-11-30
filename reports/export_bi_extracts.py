"""
Export BI-ready extracts from the governed layer.

BI tools like Tableau Public and Power BI Desktop (both free) can't connect to
a local DuckDB file from the web, so the pipeline publishes flat CSV extracts
alongside the site. Their URLs are stable, so a dashboard can be refreshed by
re-importing the same file.

    site/data/firm_monthly_metrics.csv   governed metrics + firm attributes (one row per firm-month)
    site/data/posts.csv                  post-level facts for drill-downs (current 12 months)

Usage:
    python reports/export_bi_extracts.py --warehouse warehouse/quillmark.duckdb --out site/data
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

QUERIES = {
    "firm_monthly_metrics": """
        select f.firm_name, f.segment, f.hq_region, m.*
        from marts.metrics_firm_monthly m
        join marts.dim_firms f using (firm_id)
        order by f.firm_name, m.month_start
    """,
    "posts": """
        select p.post_id, f.firm_name, f.segment, p.channel, p.content_source,
               coalesce(p.content_theme, 'Advisor-original') as content_theme,
               p.is_campaign_post, p.created_date, cast(p.published_at as date) as published_date,
               p.review_type, p.review_decision, p.flag_reason,
               round(p.review_turnaround_hours, 2) as review_turnaround_hours, p.is_within_sla,
               p.impressions, p.clicks, p.reactions + p.comments + p.shares as engagements
        from marts.fct_posts p
        join marts.dim_firms f using (firm_id)
        where p.created_at >= timestamp '2025-10-01'
    """,
}


def main(warehouse: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(warehouse), read_only=True)
    for name, sql in QUERIES.items():
        path = out / f"{name}.csv"
        con.execute(f"copy ({sql}) to '{path}' (header, delimiter ',')")
        rows = con.execute(f"select count(*) from read_csv('{path}')").fetchone()[0]
        print(f"  data/{name}.csv  {rows:,} rows  ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--warehouse", type=Path, default=Path("warehouse/quillmark.duckdb"))
    p.add_argument("--out", type=Path, default=Path("site/data"))
    a = p.parse_args()
    main(a.warehouse, a.out)
