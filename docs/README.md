# Technical guide

This is the deep-dive path. The [main README](../README.md) is the plain-English overview.

| Page | What's in it |
|---|---|
| [Architecture](architecture.md) | Pipeline layers, tool choices and why |
| [Source data](source-data.md) | The simulated source systems and the messiness built into them |
| [Metric dictionary](metric-dictionary.md) | Governed definitions for every reported metric |
| [Data model](data-model.md) | Star schema, grains, and the tests that protect them |
| [Live dbt docs & lineage graph](https://jamendozaiii.github.io/advisor-engagement-analytics/dbt-docs/) | Every model, column and test, browsable; click the lineage icon to see the full DAG |
| [BI extracts & Tableau guide](tableau-guide.md) | Downloadable governed data and a step-by-step Tableau Public build |
| [Porting to Snowflake](porting-to-snowflake.md) | How the project moves to a cloud warehouse with no model changes |
| [Design decisions](design-decisions.md) | The choices behind the build and their trade-offs |

## Run it yourself

Requires Python 3.11+.

```bash
git clone https://github.com/jamendozaiii/advisor-engagement-analytics
cd advisor-engagement-analytics
pip install -r requirements.txt
make data        # generate synthetic source exports  -> data/raw/
make load        # land them in DuckDB, untouched      -> warehouse/quillmark.duckdb
make transform   # dbt: build staging -> marts and run every test
make docs        # browse the dbt docs and lineage graph locally
```

Or all at once: `make all`.

The generator is seeded (`--seed 42`), so every run produces identical data.
