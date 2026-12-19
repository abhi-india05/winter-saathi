#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PARENT_DIR="$(dirname "$ROOT_DIR")"
PROJECT_NAME="$(basename "$ROOT_DIR")"
OUT_ZIP="${1:-$PARENT_DIR/winter-saathi.zip}"

echo "==> Packaging $ROOT_DIR into $OUT_ZIP"
rm -f "$OUT_ZIP"

cd "$PARENT_DIR"
zip -r -q "$OUT_ZIP" "$PROJECT_NAME" \
  -x "*/node_modules/*" \
  -x "*/.venv/*" \
  -x "*/venv/*" \
  -x "*/__pycache__/*" \
  -x "*.pyc" \
  -x "*.pyo" \
  -x "*/.pytest_cache/*" \
  -x "*/.mypy_cache/*" \
  -x "*/.ruff_cache/*" \
  -x "*/.aws-sam/*" \
  -x "*/dist/*" \
  -x "*/coverage/*" \
  -x "*/.git/*" \
  -x "*.sqlite" \
  -x "*.sqlite3" \
  -x "*.log" \
  -x "*/.env" \
  -x "*/samconfig.toml" \
  -x "*.pem" \
  -x "*.key"

if [ ! -s "$OUT_ZIP" ]; then
  echo "ERROR: Output archive $OUT_ZIP is missing or empty." >&2
  exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
  sha256sum "$OUT_ZIP"
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 "$OUT_ZIP"
fi
echo "Package created successfully at $OUT_ZIP"
