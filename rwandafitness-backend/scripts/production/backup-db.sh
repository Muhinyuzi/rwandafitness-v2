#!/usr/bin/env bash

set -Eeuo pipefail

umask 077

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

PYTHON="${PYTHON_BIN:-$PROJECT_ROOT/env/bin/python}"

BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/postgresql}"

cd "$PROJECT_ROOT"

if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Python virtual environment not found."
    exit 1
fi

for command in pg_dump pg_restore; do
    if ! command -v "$command" >/dev/null 2>&1; then
        echo "ERROR: Required command not found: $command"
        exit 1
    fi
done

mkdir -p "$BACKUP_DIR"

echo ""
echo "========================================"
echo " RwandaFitness - PostgreSQL Backup"
echo "========================================"

export RWANDAFITNESS_BACKUP_DIR="$BACKUP_DIR"

"$PYTHON" manage.py shell -c '
import os
import subprocess
import tempfile

from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.db import connection


if settings.DEBUG:
    raise SystemExit("ERROR: DEBUG must be False.")

if connection.vendor != "postgresql":
    raise SystemExit("ERROR: PostgreSQL is required.")

connection.ensure_connection()

db = connection.settings_dict

backup_dir = Path(
    os.environ["RWANDAFITNESS_BACKUP_DIR"]
).resolve()

timestamp = datetime.now(timezone.utc).strftime(
    "%Y%m%d_%H%M%S_%f"
)

backup_file = backup_dir / (
    f"rwandafitness_{timestamp}.dump"
)

fd, temporary_name = tempfile.mkstemp(
    prefix=".rwandafitness_",
    suffix=".tmp",
    dir=backup_dir,
)

os.close(fd)

temporary_file = Path(temporary_name)

env = os.environ.copy()

env["PGDATABASE"] = str(db["NAME"])
env["PGUSER"] = str(db["USER"])
env["PGHOST"] = str(db["HOST"] or "")
env["PGPORT"] = str(db["PORT"] or "5432")
env["PGPASSWORD"] = str(db["PASSWORD"] or "")

env["PGCONNECT_TIMEOUT"] = "15"

options = db.get("OPTIONS", {})

if options.get("sslmode"):
    env["PGSSLMODE"] = str(options["sslmode"])

try:
    print("Creating PostgreSQL backup...", flush=True)

    subprocess.run(
        [
            "pg_dump",
            "--format=custom",
            "--no-password",
            "--file",
            str(temporary_file),
        ],
        env=env,
        check=True,
    )

    if temporary_file.stat().st_size == 0:
        raise RuntimeError("Backup file is empty.")

    print("Checking backup archive...", flush=True)

    subprocess.run(
        [
            "pg_restore",
            "--list",
            str(temporary_file),
        ],
        stdout=subprocess.DEVNULL,
        check=True,
    )

    temporary_file.replace(backup_file)

    size_mb = backup_file.stat().st_size / (1024 * 1024)

    print("")
    print("Backup completed successfully.")
    print(f"File: {backup_file}")
    print(f"Size: {size_mb:.2f} MB")

finally:
    temporary_file.unlink(missing_ok=True)
'

echo ""
echo "PostgreSQL backup completed."