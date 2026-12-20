PYTHON ?= python
PYTEST ?= $(PYTHON) -m pytest
COV_ARGS := --cov=core --cov=api --cov=worker --cov-branch --cov-report=term-missing --cov-report=html --cov-report=xml

.PHONY: help install test test-unit test-integration test-e2e test-all coverage coverage-check clean

help:
	@echo "Smart Warehouse AI Forecast - Test targets:"
	@echo "  make install           Install dev/test dependencies (requirements-dev.txt)"
	@echo "  make test              Run unit tests with coverage report (HTML + XML + term)"
	@echo "  make test-unit         Run unit tests only (pytest -m unit)"
	@echo "  make test-integration  Run integration tests (pytest -m integration)"
	@echo "  make test-e2e          Run E2E tests (pytest -m e2e)"
	@echo "  make test-all          Run all pytest tests"
	@echo "  make coverage          Generate coverage report from unit tests"
	@echo "  make coverage-check    Run unit tests and enforce >= 90% coverage"
	@echo "  make clean             Remove coverage and pytest cache artifacts"

install:
	$(PYTHON) -m pip install -r requirements-dev.txt

test:
	$(PYTEST) -m unit $(COV_ARGS)

test-unit:
	$(PYTEST) -m unit

test-integration:
	$(PYTEST) -m integration

test-e2e:
	$(PYTEST) -m e2e

test-all:
	$(PYTEST)

coverage:
	$(PYTEST) -m unit $(COV_ARGS)

coverage-check:
	$(PYTEST) -m unit $(COV_ARGS) --cov-fail-under=90

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in ('htmlcov', '.pytest_cache')]; [pathlib.Path(f).unlink(missing_ok=True) for f in ('.coverage', 'coverage.xml')]"
