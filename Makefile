.PHONY: setup seed dev-backend dev-frontend test-backend test-frontend test-all lint package validate-release clean

PYTHON ?= python3

setup:
	bash scripts/setup.sh

seed:
	AWS_MODE=mock $(PYTHON) backend/seed/seed.py --reset

dev-backend:
	AWS_MODE=mock $(PYTHON) backend/src/local_server.py

dev-frontend:
	npm --prefix frontend run dev

test-backend:
	AWS_MODE=mock PYTHONPATH=backend/src:backend $(PYTHON) -m unittest discover -s backend/tests -p "test_*.py" -t backend -v

test-frontend:
	npm --prefix frontend run typecheck
	npm --prefix frontend run lint
	npm --prefix frontend run format:check
	npm --prefix frontend run test
	npm --prefix frontend run build

test-all:
	bash scripts/test-all.sh

validate-release:
	bash scripts/validate-release.sh

package:
	bash scripts/package.sh

clean:
	find backend -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf backend/.aws-sam backend/.pytest_cache backend/.mypy_cache backend/.ruff_cache frontend/dist .winter_saathi_local.sqlite
