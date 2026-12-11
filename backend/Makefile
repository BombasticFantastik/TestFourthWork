PYTHON ?= python3

.PHONY: install test unit integration acceptance coverage smoke mutation clean

install:
	$(PYTHON) -m pip install -r requirements.txt

test:
	$(PYTHON) -m pytest

unit:
	$(PYTHON) -m pytest -m unit

integration:
	$(PYTHON) -m pytest -m integration

acceptance:
	$(PYTHON) -m pytest -m acceptance

coverage:
	$(PYTHON) -m pytest -m "unit or integration" \
		--cov=app.services --cov-branch \
		--cov-report=term-missing --cov-report=html --cov-report=xml

smoke:
	./scripts/smoke.sh

mutation:
	mutmut run --max-children 4

clean:
	rm -rf .pytest_cache .coverage coverage.xml htmlcov mutants
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
