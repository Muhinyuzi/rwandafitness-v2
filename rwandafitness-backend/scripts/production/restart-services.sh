#!/usr/bin/env bash

set -Eeuo pipefail

# =========================================================
# RwandaFitness - Restart production services
# =========================================================

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/services.conf"

# =========================================================
# Usage
# =========================================================

usage() {
    echo "Usage: $0 {backend|frontend|workers|all}"
}

# =========================================================
# Helpers
# =========================================================

restart_if_active() {
    local service="$1"
    local load_state

    load_state="$(systemctl show "$service" \
        --property=LoadState --value)"

    if [[ "$load_state" == "not-found" ]]; then
        echo "[SKIP] Service not installed: $service"
        return 0
    fi

    if [[ "$load_state" != "loaded" ]]; then
        echo "[ERROR] Invalid service state: $service" >&2
        return 1
    fi

    if ! systemctl is-active --quiet "$service"; then
        echo "[SKIP] Service not active: $service"
        return 0
    fi

    echo "[INFO] Restarting $service"

    sudo systemctl try-restart "$service"

    if ! systemctl is-active --quiet "$service"; then
        echo "[ERROR] Service is not active: $service" >&2
        return 1
    fi

    echo "[OK] $service"
}

restart_workers() {
    local service

    for service in "${WORKER_SERVICES[@]}"; do
        restart_if_active "$service"
    done
}

# =========================================================
# Arguments
# =========================================================

MODE="${1:-backend}"

if [[ "$#" -gt 1 ]]; then
    usage
    exit 1
fi

case "$MODE" in
    backend|frontend|workers|all)
        ;;
    -h|--help)
        usage
        exit 0
        ;;
    *)
        usage
        exit 1
        ;;
esac

# =========================================================
# Production safety
# =========================================================

if [[ ! -d "$BACKEND_ROOT" || ! -x "$PYTHON_BIN" ]]; then
    echo "[ERROR] Production environment not found." >&2
    exit 1
fi

# =========================================================
# PostgreSQL preflight
# =========================================================

if [[ "$MODE" != "frontend" ]]; then

    if ! command -v pg_isready >/dev/null 2>&1; then
        echo "[ERROR] pg_isready not installed." >&2
        exit 1
    fi

    if ! pg_isready \
        -h "$POSTGRESQL_HOST" \
        -p "$POSTGRESQL_PORT" >/dev/null; then

        echo "[ERROR] PostgreSQL is unavailable." >&2
        exit 1

    fi

    echo "[OK] PostgreSQL is available."

fi

# =========================================================
# Restart operation
# =========================================================

echo "========================================"
echo " RwandaFitness - Restart Services"
echo " Mode: $MODE"
echo "========================================"

case "$MODE" in

    backend)
        restart_if_active "$BACKEND_SERVICE"
        restart_workers
        ;;

    frontend)
        restart_if_active "$FRONTEND_SERVICE"
        ;;

    workers)
        restart_workers
        ;;

    all)
        restart_if_active "$BACKEND_SERVICE"
        restart_workers
        restart_if_active "$FRONTEND_SERVICE"
        ;;

esac

echo "========================================"
echo "[OK] Restart operation completed."
echo "========================================"