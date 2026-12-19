#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "==> Validating Winter Saathi release structure, security hygiene, and tests"

REQUIRED_FILES=(
  "README.md"
  "LICENSE"
  ".gitignore"
  ".editorconfig"
  ".prettierrc"
  "package.json"
  "Makefile"
  "amplify.yml"
  "backend/template.yaml"
  "backend/samconfig.toml.example"
  "backend/.env.example"
  "backend/requirements.txt"
  "backend/requirements-dev.txt"
  "backend/pyproject.toml"
  "backend/seed/seed.py"
  "frontend/package.json"
  "frontend/.env.example"
  "frontend/vite.config.ts"
  "frontend/public/manifest.webmanifest"
  "frontend/public/audio-processor.js"
  "docs/1. PRD - Winter Saathi.pdf"
  "docs/2. Technical Requirements - Winter Saathi.pdf"
  "docs/3. Schema - Winter Saathi.pdf"
  "docs/4. Deployment - Winter Saathi.pdf"
  "docs/5. Ideation - Winter Saathi.pdf"
  "docs/6. App Flow - Winter Saathi.pdf"
  "docs/ARCHITECTURE.md"
  "docs/IMPLEMENTATION_DECISIONS.md"
  "docs/API_REFERENCE.md"
  "docs/SECURITY.md"
  "docs/TESTING.md"
  "infrastructure/architecture/architecture.mmd"
  ".github/workflows/ci.yml"
)

for f in "${REQUIRED_FILES[@]}"; do
  if [ ! -f "$f" ]; then
    echo "ERROR: Required release file missing: $f" >&2
    exit 1
  fi
done

echo "==> Checking no secret or real env files are staged"
for forbidden in ".env" "backend/.env" "frontend/.env" "backend/samconfig.toml"; do
  if [ -f "$forbidden" ]; then
    echo "WARNING: Local file present ($forbidden) — ensure it is excluded from release archives."
  fi
done

echo "==> Running Python compile + unittest suite"
"$PYTHON_BIN" -m compileall -q backend/src backend/tests backend/seed backend/scripts
AWS_MODE=mock PYTHONPATH=backend/src:backend "$PYTHON_BIN" -m unittest discover -s backend/tests -p "test_*.py" -t backend -v

echo "==> Release validation passed (backend & structure)."
