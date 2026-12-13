#!/usr/bin/env bash

set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

PYTHON="${PYTHON_BIN:-$PROJECT_ROOT/env/bin/python}"

cd "$PROJECT_ROOT"

if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Python virtual environment not found: $PYTHON"
    exit 1
fi

echo ""
echo "========================================"
echo " RwandaFitness - Production Checks"
echo "========================================"

echo ""
echo "[1/6] Checking production configuration"

"$PYTHON" manage.py shell -c '
from django.conf import settings
from django.db import connection

if settings.DEBUG:
    raise SystemExit("ERROR: DEBUG must be False in production.")

if connection.vendor != "postgresql":
    raise SystemExit("ERROR: PostgreSQL is required.")

connection.ensure_connection()

print("Production configuration: OK")
print("PostgreSQL connection: OK")
'

echo ""
echo "[2/6] Django deployment checks"

"$PYTHON" manage.py check --deploy --fail-level WARNING

echo ""
echo "[3/6] Migration consistency"

"$PYTHON" manage.py makemigrations --check --dry-run

echo ""
echo "[4/6] Pending migrations"

"$PYTHON" manage.py migrate --check

echo ""
echo "[5/6] Procrastinate tasks"

"$PYTHON" manage.py shell -c '
from procrastinate.contrib.django import app

required_tasks = {
    "contests.tasks.close_expired_contests",
    "contests.tasks.dispatch_contest_jobs",
    "contests.tasks.process_contest_notification_job",
    "contests.tasks.reconcile_individual_notifications",
    "newsletter.tasks.dispatch_newsletter_campaigns",
    "newsletter.tasks.process_newsletter_campaign",
}

missing_tasks = required_tasks - set(app.tasks)

if missing_tasks:
    raise SystemExit(
        "Missing tasks: " + ", ".join(sorted(missing_tasks))
    )

for task in sorted(required_tasks):
    print(f"OK: {task}")
'

echo ""
echo "[6/6] Automation configuration"

"$PYTHON" manage.py shell -c '
from django.conf import settings

print(
    "Newsletter sending:",
    getattr(settings, "NEWSLETTER_SENDING_ENABLED", False)
)

print(
    "Contests automation:",
    getattr(settings, "CONTESTS_AUTOMATION_ENABLED", False)
)
'

echo ""
echo "All production checks passed."