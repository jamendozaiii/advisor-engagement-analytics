.PHONY: data load transform incremental semantic site docs all clean

data:   ## Generate synthetic source exports into data/raw/
	python generator/generate_data.py --out data/raw --seed 42

load:   ## Load raw exports into the DuckDB warehouse
	python pipelines/load_raw.py --source data/raw --warehouse warehouse/quillmark.duckdb

transform:  ## Build and test all dbt models
	cd transform && dbt build --profiles-dir .

docs:   ## Generate and serve dbt documentation (lineage graph)
	cd transform && dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .

incremental:  ## Prove the incremental model gives the same result as a full build
	python pipelines/check_incremental.py

semantic:  ## Validate the dbt Semantic Layer and reconcile it with the governed metrics table
	cd transform && DBT_PROFILES_DIR=. mf validate-configs
	python pipelines/reconcile_semantic_layer.py

site:   ## Build the static report site into site/
	python reports/build_site.py --warehouse warehouse/quillmark.duckdb --out site
	cd transform && dbt docs generate --profiles-dir . --static
	mkdir -p site/dbt-docs && cp transform/target/static_index.html site/dbt-docs/index.html
	python reports/export_bi_extracts.py --warehouse warehouse/quillmark.duckdb --out site/data

all: data load transform incremental semantic site

clean:
	rm -rf data warehouse site transform/target transform/logs
