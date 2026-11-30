# Porting to Snowflake

This project runs on DuckDB because it's free and runs anywhere. Snowflake only offers a time-limited trial, after which a paid account is needed, so the project is built to **move to a cloud warehouse when there's a reason to**, with no changes to any model.

> **Status:** the warehouse-specific SQL is isolated and implemented for Snowflake and BigQuery, but it has **not yet been run against a live Snowflake account**. Treat the first run as a validation step.

## Why it ports cleanly

| Concern | How it's handled |
|---|---|
| Date arithmetic | dbt's cross-database macros (`dbt.datediff`, `dbt.dateadd`) compile to each warehouse's own syntax |
| Conditional counts | `count_if()` and `median(case when …)` work on both DuckDB and Snowflake (no `FILTER` clauses) |
| Timestamp parsing | `to_utc()` is dispatched per warehouse ([`macros/clean.sql`](../transform/macros/clean.sql)) |
| Calendar spines | `month_spine()` / `day_spine()` are dispatched per warehouse ([`macros/spines.sql`](../transform/macros/spines.sql)); these are the only warehouse-specific SQL in the project |
| Everything else | `qualify`, `group by all`, `last_day`, `median`, `md5` are supported on both DuckDB and Snowflake |

The models were refactored to this portable form and verified to produce **identical results** on DuckDB (same checksums for review turnaround, SLA counts, adoption and activation metrics).

## Steps

### 1. Set up Snowflake (one time, as an admin)

```sql
create warehouse if not exists TRANSFORMING with warehouse_size = 'XSMALL' auto_suspend = 60 auto_resume = true;
create database if not exists QUILLMARK;
create schema if not exists QUILLMARK.RAW;
create role if not exists TRANSFORMER;
grant usage on warehouse TRANSFORMING to role TRANSFORMER;
grant all on database QUILLMARK to role TRANSFORMER;
grant all on schema QUILLMARK.RAW to role TRANSFORMER;
grant role TRANSFORMER to user <your_user>;
```

`auto_suspend = 60` stops the warehouse after a minute idle. That matters on a trial's limited credits.

### 2. Load the raw files (replaces `pipelines/load_raw.py`)

Generate the CSVs locally with `make data`, then for each file (shown for posts):

```sql
use role TRANSFORMER; use warehouse TRANSFORMING; use schema QUILLMARK.RAW;

create or replace file format csv_text type = csv parse_header = true
  field_optionally_enclosed_by = '"' empty_field_as_null = true;
create or replace stage raw_stage file_format = csv_text;

-- from SnowSQL / Snowflake CLI on your machine:
-- PUT file://data/raw/platform/posts.csv @raw_stage/platform/ auto_compress=true;

create or replace table platform__posts using template (
  select array_agg(object_construct(*)) within group (order by order_id)
  from table(infer_schema(location => '@raw_stage/platform/posts.csv.gz', file_format => 'csv_text'))
);
copy into platform__posts from @raw_stage/platform/posts.csv.gz
  file_format = (format_name = 'csv_text') match_by_column_name = case_insensitive;
```

Keep the same table names as the DuckDB raw schema (`crm__accounts`, `platform__posts`, …) so `_sources.yml` needs no changes. To keep the "everything lands as text" rule, cast inferred columns to `varchar` or create the tables explicitly with `varchar` columns. The load metadata columns (`_source_file`, `_loaded_at`) can be added with `metadata$filename` and `current_timestamp()` in the `COPY` select. In production this step would be an ingestion tool (Fivetran, Airbyte, Snowpipe) instead.

### 3. Point dbt at Snowflake

```bash
pip install dbt-snowflake
export SNOWFLAKE_ACCOUNT=... SNOWFLAKE_USER=... SNOWFLAKE_PASSWORD=...
```

Copy the `snowflake` output from [`transform/profiles.snowflake.example.yml`](../transform/profiles.snowflake.example.yml) into `transform/profiles.yml`, then:

```bash
cd transform
dbt build --target snowflake            # models + all 69 data tests
```

If every test passes, the port is done. The tests are the acceptance criteria.

### 4. Semantic layer and reports

- **Semantic layer:** `pip install "dbt-metricflow[snowflake]"`, then `mf validate-configs` and `python pipelines/reconcile_semantic_layer.py` (point it at Snowflake instead of the DuckDB file).
- **Reports:** `reports/build_site.py` reads DuckDB. For Snowflake, swap the connection for `snowflake.connector`; the SQL is standard. A BI tool (Tableau, Power BI, Looker) would read `metrics_firm_monthly` directly.

## What about BigQuery?

BigQuery's free sandbox needs no credit card and doesn't expire, though tables in it are deleted after 60 days. That makes it the cheapest cloud option for a demo. The spine and timestamp macros already have `bigquery__` versions, but BigQuery spells some functions differently (`countif`, and no `median`), so it would need two more small dispatched macros. Snowflake is the priority because it's what most financial-services data teams run.
