.PHONY: install extract dbt run docs test lint fixtures clean

install:
	pip install -e ".[dev]"

extract:
	python -m bcb_elt.extract_load

dbt:
	cd dbt && dbt build --profiles-dir .

run: extract dbt

docs:
	cd dbt && dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .

test:
	pytest -v

lint:
	ruff check .

fixtures:
	python scripts/make_fixtures.py tests/fixtures

clean:
	rm -rf data dbt/target dbt/logs .pytest_cache
