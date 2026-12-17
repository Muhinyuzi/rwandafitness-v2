#!/usr/bin/env bash

set -Eeuo pipefail

# =========================================================
# RwandaFitness - Production service logs
# =========================================================

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/services.conf"

# =========================================================
# Usage
# =========================================================

usage() {
    echo "Usage: $0 SERVICE [OPTIONS]"
    echo
    echo "Services:"
    echo "  backend      Gunicorn / Django"
    echo "  frontend     Next.js"
    echo "  newsletter   Newsletter worker"
    echo "  contests     Contests worker"
    echo "  cleanup      Newsletter cleanup"
    echo "  timer        Newsletter cleanup timer"
    echo "  postgres     PostgreSQL"
    echo "  nginx        Nginx"
    echo "  workers      All background workers"
    echo "  all          All monitored services"
    echo
    echo "Options:"
    echo "  -n NUMBER    Number of lines (default: 100)"
    echo "  -f           Follow logs in real time"
    echo "  --since TIME Show logs since specified time"
    echo "  -h, --help   Show help"
}

# =========================================================
# Arguments
# =========================================================

if [[ "$#" -eq 0 ]]; then
    usage
    exit 0
fi

TARGET="$1"
shift

LINES=100
FOLLOW=false
SINCE=""

while [[ "$#" -gt 0 ]]; do

    case "$1" in

        -n)
            if [[ "$#" -lt 2 || ! "${2:-}" =~ ^[1-9][0-9]*$ ]]; then
                echo "[ERROR] Invalid number of lines." >&2
                exit 1
            fi

            LINES="$2"
            shift 2
            ;;

        -f)
            FOLLOW=true
            shift
            ;;

        --since)
            if [[ "$#" -lt 2 || -z "${2:-}" ]]; then
                echo "[ERROR] Missing time value." >&2
                exit 1
            fi

            SINCE="$2"
            shift 2
            ;;

        -h|--help)
            usage
            exit 0
            ;;

        *)
            echo "[ERROR] Unknown option: $1" >&2
            usage
            exit 1
            ;;

    esac

done

# =========================================================
# Service selection
# =========================================================

SERVICES=()

case "$TARGET" in

    backend)
        SERVICES=("$BACKEND_SERVICE")
        ;;

    frontend)
        SERVICES=("$FRONTEND_SERVICE")
        ;;

    newsletter)
        SERVICES=("$NEWSLETTER_SERVICE")
        ;;

    contests)
        SERVICES=("$CONTESTS_SERVICE")
        ;;

    cleanup)
        SERVICES=("$NEWSLETTER_CLEANUP_SERVICE")
        ;;

    timer)
        SERVICES=("$NEWSLETTER_CLEANUP_TIMER")
        ;;

    postgres)
        SERVICES=("$POSTGRESQL_SERVICE")
        ;;

    nginx)
        SERVICES=("$NGINX_SERVICE")
        ;;

    workers)
        SERVICES=("${WORKER_SERVICES[@]}")
        ;;

    all)
        SERVICES=(
            "${MONITORED_SERVICES[@]}"
            "$NEWSLETTER_CLEANUP_SERVICE"
            "$NEWSLETTER_CLEANUP_TIMER"
        )
        ;;

    -h|--help)
        usage
        exit 0
        ;;

    *)
        echo "[ERROR] Unknown service: $TARGET" >&2
        usage
        exit 1
        ;;

esac

# =========================================================
# Build journalctl command
# =========================================================

ARGS=(
    --no-pager
    --utc
    --output=short-iso
    --lines="$LINES"
)

for service in "${SERVICES[@]}"; do
    ARGS+=("--unit=$service")
done

if [[ "$FOLLOW" == true ]]; then
    ARGS+=("--follow")
fi

if [[ -n "$SINCE" ]]; then
    ARGS+=("--since=$SINCE")
fi

# =========================================================
# Display logs
# =========================================================

echo "========================================"
echo " RwandaFitness - Production Logs"
echo " Target: $TARGET"
echo "========================================"

sudo journalctl "${ARGS[@]}"