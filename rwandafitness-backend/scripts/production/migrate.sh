#!/usr/bin/env bash

set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

PYTHON="${PYTHON_BIN:-$PROJECT_ROOT/env/bin/python}"

cd "$PROJECT_ROOT"

if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Python virtual environment not found: $PYTHON"
    exit 1
fi

PLAN_ONLY=false

case "${1:-}" in
    --plan)
        PLAN_ONLY=true
        ;;
    "")
        ;;
    *)
        echo "Usage: $0 [--plan]"
        exit 1
        ;;
esac

echo ""
echo "========================================"
echo " RwandaFitness - Production Migrations"
echo "========================================"

echo ""
echo "[1/6] Checking production configuration"

"$PYTHON" manage.py shell -c '
from django.conf import settings
from django.db import connection

if settings.DEBUG:
    raise SystemExit("ERROR: DEBUG must be False.")

if connection.vendor != "postgresql":
    raise SystemExit("ERROR: PostgreSQL is required.")

connection.ensure_connection()

print("Production configuration: OK")
print("PostgreSQL connection: OK")
'

echo ""
echo "[2/6] Django system check"

"$PYTHON" manage.py check

echo ""
echo "[3/6] Migration consistency"

"$PYTHON" manage.py makemigrations --check --dry-run

echo ""
echo "[4/6] Migration plan"

"$PYTHON" manage.py migrate --plan

if [[ "$PLAN_ONLY" == "true" ]]; then
    echo ""
    echo "Plan-only mode. No migrations applied."
    exit 0
fi

echo ""
echo "[5/6] Creating database backup"

bash "$PROJECT_ROOT/scripts/production/backup-db.sh"

echo ""
echo "[6/6] Applying migrations"

"$PYTHON" manage.py migrate --noinput

echo ""
echo "Running final checks..."

"$PYTHON" manage.py migrate --check
"$PYTHON" manage.py check

echo ""
echo "Production migrations completed successfully."