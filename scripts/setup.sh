#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "==> Setting up Winter Saathi workspace at $ROOT_DIR"

if [ ! -f backend/.env ] && [ -f backend/.env.example ]; then
  cp backend/.env.example backend/.env
  echo "Created backend/.env from backend/.env.example"
fi

if [ ! -f frontend/.env ] && [ -f frontend/.env.example ]; then
  cp frontend/.env.example frontend/.env
  echo "Created frontend/.env from frontend/.env.example"
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 is required (Python 3.12 recommended)." >&2
  exit 1
fi

echo "==> Creating Python virtual environment (.venv) and installing backend dependencies"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements-dev.txt

if ! command -v npm >/dev/null 2>&1; then
  echo "ERROR: Node.js / npm (Node 20+) is required to install frontend dependencies." >&2
  exit 1
fi

echo "==> Installing frontend dependencies inside frontend/ (aligned with Amplify appRoot: frontend)"
if [ -f frontend/package-lock.json ]; then
  npm --prefix frontend ci
else
  npm --prefix frontend install
fi

echo "==> Seeding local mock database with synthetic Kamala Devi history"
AWS_MODE=mock python backend/seed/seed.py --reset

echo "Setup complete. Run 'make dev-backend' and 'make dev-frontend' in separate terminals."
