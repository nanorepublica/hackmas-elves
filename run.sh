#!/usr/bin/env bash
# Starts the workshop on port 8080.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"

uv sync --frozen --quiet
uv run --frozen python manage.py migrate --noinput
exec uv run --frozen gunicorn workshop.wsgi --bind 0.0.0.0:8080 --workers 1 --threads 4 --timeout 180
