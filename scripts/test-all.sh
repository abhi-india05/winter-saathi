#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
fi

echo "==> 1. Compiling all Python backend source & test files"
"$PYTHON_BIN" -m compileall -q backend/src backend/tests backend/seed backend/scripts

echo "==> 2. Running backend automated test suite"
if "$PYTHON_BIN" -m pytest --version >/dev/null 2>&1; then
  (cd backend && AWS_MODE=mock "$PYTHON_BIN" -m pytest)
else
  AWS_MODE=mock PYTHONPATH=backend/src:backend "$PYTHON_BIN" -m unittest discover -s backend/tests -p "test_*.py" -t backend -v
fi

if command -v ruff >/dev/null 2>&1; then
  echo "==> 3. Running Ruff linter"
  (cd backend && ruff check src tests seed scripts)
else
  echo "INFO: ruff not installed; skipping Ruff lint."
fi

if command -v mypy >/dev/null 2>&1; then
  echo "==> 4. Running mypy type check"
  (cd backend && mypy src)
else
  echo "INFO: mypy not installed; skipping mypy."
fi

if command -v sam >/dev/null 2>&1; then
  echo "==> 5. Validating AWS SAM template"
  (cd backend && sam validate --lint)
else
  echo "INFO: AWS SAM CLI not installed; skipping sam validate."
fi

if command -v npm >/dev/null 2>&1; then
  echo "==> 6. Running frontend typecheck, lint, format check, tests, and production build"
  npm --prefix frontend run typecheck
  npm --prefix frontend run lint
  npm --prefix frontend run format:check
  npm --prefix frontend run test
  npm --prefix frontend run build
else
  echo "ERROR: npm not installed; cannot verify frontend build/tests." >&2
  exit 1
fi

echo "All checks completed successfully."
