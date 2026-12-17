#!/usr/bin/env bash

set -Eeuo pipefail

umask 077

# =========================================================
# CONFIGURATION
# =========================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/services.conf"

export PYTHON_BIN
export BACKUP_DIR

DEPLOY_BRANCH="main"
DEPLOY_REMOTE="origin"

LOCK_DIR="$HOME/.rwandafitness"
LOCK_FILE="$LOCK_DIR/deploy.lock"

PLAN_ONLY=false
STAGE="Initialization"
DEPLOY_STARTED=false

ACTIVE_SERVICES=()

OLD_COMMIT=""
TARGET_COMMIT=""

# =========================================================
# HELPERS
# =========================================================

log() {
    printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"
}

fail() {
    log "ERROR: $*"
    exit 1
}

on_exit() {
    local exit_code=$?

    if [[ "$exit_code" -ne 0 ]]; then
        echo ""
        echo "========================================"
        echo " DEPLOYMENT FAILED"
        echo "========================================"

        echo "Stage: $STAGE"
        echo "Exit code: $exit_code"
        echo "Previous commit: ${OLD_COMMIT:-unknown}"
        echo "Target commit: ${TARGET_COMMIT:-unknown}"

        if [[ "$DEPLOY_STARTED" == "true" ]]; then
            echo ""
            echo "Previously active services:"

            for service in "${ACTIVE_SERVICES[@]}"; do
                echo " - $service"
            done

            echo ""
            echo "Services may be stopped or partially restored."
            echo "Manual investigation is required."
            echo "No automatic database rollback was attempted."
            echo ""
            echo "Run:"
            echo "  bash $SCRIPT_DIR/status.sh"
        fi
    fi
}

trap on_exit EXIT

usage() {
    echo "Usage: $0 [--plan]"
    echo ""
    echo "Options:"
    echo "  --plan    Inspect deployment without applying it"
    echo "  --help    Show this help"
}

service_exists() {
    local service="$1"
    local load_state

    load_state="$(
        systemctl show \
            --property=LoadState \
            --value \
            "$service"
    )"

    [[ "$load_state" == "loaded" ]]
}

remember_service() {
    local service="$1"

    if ! service_exists "$service"; then
        log "Service not installed: $service"
        return 0
    fi

    if systemctl is-active --quiet "$service"; then
        ACTIVE_SERVICES+=("$service")
        log "Previously active: $service"
    else
        log "Previously inactive: $service"
    fi
}

was_active() {
    local service="$1"
    local active_service

    for active_service in "${ACTIVE_SERVICES[@]}"; do
        if [[ "$active_service" == "$service" ]]; then
            return 0
        fi
    done

    return 1
}

stop_service() {
    local service="$1"

    if ! service_exists "$service"; then
        return 0
    fi

    log "Stopping $service"

    sudo systemctl stop "$service"

    if systemctl is-active --quiet "$service"; then
        fail "Unable to stop $service"
    fi
}

restore_service() {
    local service="$1"

    if ! was_active "$service"; then
        log "Keeping inactive: $service"
        return 0
    fi

    log "Starting $service"

    sudo systemctl start "$service"

    if ! systemctl is-active --quiet "$service"; then
        fail "Unable to start $service"
    fi
}

# =========================================================
# ARGUMENTS
# =========================================================

if [[ "$#" -gt 1 ]]; then
    usage
    exit 1
fi

case "${1:-}" in
    --plan)
        PLAN_ONLY=true
        ;;
    --help|-h)
        usage
        exit 0
        ;;
    "")
        ;;
    *)
        usage
        exit 1
        ;;
esac

echo ""
echo "========================================"
echo " RwandaFitness - Backend Deployment"
echo "========================================"

# =========================================================
# 1. ENVIRONMENT VALIDATION
# =========================================================

STAGE="Environment validation"

log "[1/12] Checking production environment"

if [[ "$(id -un)" != "$APP_USER" ]]; then
    fail "Run this script as $APP_USER."
fi

if [[ ! -d "$APP_ROOT/.git" ]]; then
    fail "Git repository not found: $APP_ROOT"
fi

if [[ ! -d "$BACKEND_ROOT" ]]; then
    fail "Backend directory not found."
fi

if [[ ! -x "$PYTHON_BIN" ]]; then
    fail "Python virtual environment not found."
fi

for command in git flock systemctl pg_isready curl; do
    if ! command -v "$command" >/dev/null 2>&1; then
        fail "Required command not found: $command"
    fi
done

cd "$APP_ROOT"

# =========================================================
# 2. DEPLOYMENT LOCK
# =========================================================

STAGE="Deployment lock"

log "[2/12] Acquiring deployment lock"

mkdir -p "$LOCK_DIR"

exec 9>"$LOCK_FILE"

if ! flock -n 9; then
    fail "Another deployment is already running."
fi

# =========================================================
# 3. GIT VALIDATION
# =========================================================

STAGE="Git validation"

log "[3/12] Checking Git repository"

CURRENT_BRANCH="$(git branch --show-current)"

if [[ "$CURRENT_BRANCH" != "$DEPLOY_BRANCH" ]]; then
    fail "Production branch must be $DEPLOY_BRANCH."
fi

if [[ -n "$(git status --porcelain)" ]]; then
    git status --short

    fail "Git working tree is not clean."
fi

OLD_COMMIT="$(git rev-parse HEAD)"

# =========================================================
# 4. FETCH TARGET COMMIT
# =========================================================

STAGE="Fetch target commit"

log "[4/12] Fetching production branch"

git fetch "$DEPLOY_REMOTE" "$DEPLOY_BRANCH"

TARGET_COMMIT="$(git rev-parse FETCH_HEAD)"

if ! git merge-base --is-ancestor \
    "$OLD_COMMIT" "$TARGET_COMMIT"; then

    fail "Fast-forward deployment is not possible."
fi

echo ""
echo "Current commit: $OLD_COMMIT"
echo "Target commit:  $TARGET_COMMIT"

echo ""
echo "Incoming changes:"

git log --oneline "$OLD_COMMIT..$TARGET_COMMIT"

# =========================================================
# 5. BACKEND-ONLY VALIDATION
# =========================================================

STAGE="Deployment scope validation"

log "[5/12] Checking deployment scope"

if ! git diff --quiet \
    "$OLD_COMMIT" \
    "$TARGET_COMMIT" \
    -- rwandafitness-frontend/; then

    echo ""
    echo "Frontend changes detected:"

    git diff --name-only \
        "$OLD_COMMIT" \
        "$TARGET_COMMIT" \
        -- rwandafitness-frontend/

    fail "Combined backend/frontend deployment required."
fi

if [[ "$PLAN_ONLY" == "true" ]]; then
    echo ""
    echo "Deployment plan:"
    echo ""

    git diff --stat "$OLD_COMMIT" "$TARGET_COMMIT"

    echo ""
    echo "Plan completed."
    echo "No application code or services changed."
    exit 0
fi

if [[ "$OLD_COMMIT" == "$TARGET_COMMIT" ]]; then
    log "Already up to date."
    exit 0
fi

# =========================================================
# 6. PRODUCTION PREFLIGHT
# =========================================================

STAGE="Production preflight"

log "[6/12] Checking production readiness"

sudo -v

pg_isready \
    -h "$POSTGRESQL_HOST" \
    -p "$POSTGRESQL_PORT"

cd "$BACKEND_ROOT"

"$PYTHON_BIN" manage.py shell -c '
from django.conf import settings
from django.db import connection

if settings.DEBUG:
    raise SystemExit("ERROR: DEBUG must be False.")

if connection.vendor != "postgresql":
    raise SystemExit("ERROR: PostgreSQL is required.")

connection.ensure_connection()

print("Production database: OK")
'

"$PYTHON_BIN" manage.py check

"$PYTHON_BIN" manage.py migrate --check

if ! systemctl is-active --quiet "$BACKEND_SERVICE"; then
    fail "Backend service must be active before deployment."
fi

# =========================================================
# 7. SAVE SERVICE STATES
# =========================================================

STAGE="Saving service states"

log "[7/12] Recording active services"

remember_service "$BACKEND_SERVICE"
remember_service "$NEWSLETTER_SERVICE"
remember_service "$CONTESTS_SERVICE"
remember_service "$NEWSLETTER_CLEANUP_TIMER"

DEPLOY_STARTED=true

# =========================================================
# 8. STOP BACKEND SERVICES
# =========================================================

STAGE="Stopping services"

log "[8/12] Stopping backend services"

stop_service "$NEWSLETTER_CLEANUP_TIMER"
stop_service "$NEWSLETTER_CLEANUP_SERVICE"

stop_service "$NEWSLETTER_SERVICE"
stop_service "$CONTESTS_SERVICE"

stop_service "$BACKEND_SERVICE"

# =========================================================
# 9. UPDATE CODE AND DEPENDENCIES
# =========================================================

STAGE="Updating application code"

log "[9/12] Updating backend code"

cd "$APP_ROOT"

git merge --ff-only "$TARGET_COMMIT"

cd "$BACKEND_ROOT"

STAGE="Installing Python dependencies"

log "Installing Python dependencies"

"$PYTHON_BIN" -m pip install \
    --disable-pip-version-check \
    -r requirements.txt

"$PYTHON_BIN" -m pip check

# =========================================================
# 10. DATABASE MIGRATIONS
# =========================================================

STAGE="Database backup and migrations"

log "[10/12] Running database migrations"

# migrate.sh already creates a PostgreSQL backup.
# Do not call backup-db.sh again.

bash "$BACKEND_ROOT/scripts/production/migrate.sh"

# =========================================================
# 11. STATIC FILES AND FINAL CHECKS
# =========================================================

STAGE="Static files and final checks"

log "[11/12] Collecting static files"

"$PYTHON_BIN" manage.py collectstatic --noinput

log "Running final production checks"

bash "$BACKEND_ROOT/scripts/production/check.sh"

# =========================================================
# 12. RESTORE SERVICES
# =========================================================

STAGE="Restoring backend service"

log "[12/12] Restoring services"

restore_service "$BACKEND_SERVICE"

STAGE="Backend HTTP verification"

HTTP_READY=false

for attempt in {1..15}; do

    HTTP_CODE="$(
        curl \
            --silent \
            --output /dev/null \
            --write-out '%{http_code}' \
            --connect-timeout 3 \
            --max-time 5 \
            -H 'Host: rwandafitness.com' \
            -H 'X-Forwarded-Proto: https' \
            "http://$BACKEND_HOST:$BACKEND_PORT/admin/login/" \
            || true
    )"

    if [[ "$HTTP_CODE" == "200" ]]; then
        HTTP_READY=true
        break
    fi

    log "Waiting for backend: attempt $attempt/15"

    sleep 2

done

if [[ "$HTTP_READY" != "true" ]]; then
    fail "Backend HTTP verification failed."
fi

log "Backend HTTP verification: OK"

STAGE="Restoring workers"

restore_service "$NEWSLETTER_SERVICE"
restore_service "$CONTESTS_SERVICE"

STAGE="Restoring maintenance timer"

restore_service "$NEWSLETTER_CLEANUP_TIMER"

# =========================================================
# SUCCESS
# =========================================================

STAGE="Completed"

echo ""
echo "========================================"
echo " DEPLOYMENT COMPLETED SUCCESSFULLY"
echo "========================================"

echo ""
echo "Previous commit: $OLD_COMMIT"
echo "Deployed commit: $(git -C "$APP_ROOT" rev-parse HEAD)"

echo ""
echo "Backup directory: $BACKUP_DIR"

echo ""
echo "Backend deployment completed."