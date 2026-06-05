#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ ! -d .venv ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -e ".[dev]"
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Created .env from .env.example — set VETOS_API_KEY to match VetOS PETOS_API_KEY"
fi

# Bind 0.0.0.0 so VetOS in Docker can reach petOS via host.docker.internal:8001
exec .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port "${PORT:-8001}"
