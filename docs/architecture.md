# Architecture

```mermaid
flowchart LR
    subgraph Sources["Source systems (simulated)"]
        CRM["CRM<br/>accounts, contracts"]
        PLAT["Engagement platform<br/>advisors, posts, campaigns,<br/>content, messages, leads"]
        COMP["Compliance<br/>review events"]
    end
    GEN["generator/<br/>generate_data.py"] --> Sources
    Sources -->|CSV exports| LOAD["pipelines/<br/>load_raw.py"]
    LOAD --> RAW[("DuckDB<br/>raw schema")]
    RAW --> STG["dbt staging<br/>clean · type · dedupe"]
    STG --> INT["dbt intermediate<br/>business logic"]
    INT --> MARTS["dbt marts<br/>facts & dimensions"]
    MARTS --> SEM["Semantic layer<br/>governed metrics"]
    SEM --> DASH["Dashboards &<br/>business review report"]
```

## Layers

| Layer | Purpose | Rule of thumb |
|---|---|---|
| **raw** | Exact copy of source exports, every column as text, plus `_source_file` and `_loaded_at` | Never edited by hand; reloadable at any time |
| **staging** | One model per source table: rename, cast types, normalise timestamps to UTC, standardise categories, remove duplicates | No joins, no business logic |
| **intermediate** | Reusable business logic (e.g. review turnaround, advisor activity status by month) | Not exposed to dashboards |
| **marts** | Star schema: facts and dimensions that dashboards query | Tested, documented, stable |
| **semantic layer** | Metric definitions in code, matching the [metric dictionary](metric-dictionary.md) | The only place a metric is defined |

## Tool choices

| Need | Choice | Why | At a larger company |
|---|---|---|---|
| Warehouse | DuckDB | Free, runs in a single file, anyone can clone and run it | Snowflake: warehouse-specific SQL is isolated in macros ([porting guide](porting-to-snowflake.md)) |
| Transformation | dbt Core | Industry standard for SQL-based modeling, testing and docs | Same (dbt Cloud or Core) |
| Load | Python | Simple and transparent for file sources | Fivetran, Airbyte, dlt |
| Orchestration | GitHub Actions | Free scheduled runs and CI for a public repo | Airflow, Dagster, dbt Cloud jobs |
