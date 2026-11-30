.PHONY: data load all clean

data:   ## Generate synthetic source exports into data/raw/
	python generator/generate_data.py --out data/raw --seed 42

load:   ## Load raw exports into the DuckDB warehouse
	python pipelines/load_raw.py --source data/raw --warehouse warehouse/quillmark.duckdb

all: data load

clean:
	rm -rf data warehouse
