#!/usr/bin/env bash

set -Eeuo pipefail

# =========================================================
# RwandaFitness - Production infrastructure status
# =========================================================

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/services.conf"

# =========================================================
# Colors
# =========================================================

GREEN=""
RED=""
YELLOW=""
CYAN=""
RESET=""

if [[ -t 1 ]]; then
    GREEN=$'\033[0;32m'
    RED=$'\033[0;31m'
    YELLOW=$'\033[0;33m'
    CYAN=$'\033[0;36m'
    RESET=$'\033[0m'
fi

# =========================================================
# Helpers
# =========================================================

section() {
    echo
    printf "${CYAN}===== %s =====${RESET}\n" "$1"
}

service_status() {
    local service="$1"
    local load_state
    local active_state
    local enabled_state

    load_state="$(systemctl show "$service" \
        --property=LoadState --value 2>/dev/null || true)"

    if [[ "$load_state" == "not-found" ]]; then
        printf "%-45s ${YELLOW}NOT INSTALLED${RESET}\n" "$service"
        return 0
    fi

    if [[ "$load_state" != "loaded" ]]; then
        printf "%-45s ${YELLOW}UNKNOWN (%s)${RESET}\n" \
            "$service" "${load_state:-unavailable}"
        return 0
    fi

    active_state="$(systemctl is-active "$service" 2>/dev/null || true)"
    enabled_state="$(systemctl is-enabled "$service" 2>/dev/null || true)"

    case "$active_state" in
        active)
            printf "%-45s ${GREEN}ACTIVE${RESET} (%s)\n" \
                "$service" "$enabled_state"
            ;;
        failed)
            printf "%-45s ${RED}FAILED${RESET} (%s)\n" \
                "$service" "$enabled_state"
            ;;
        *)
            printf "%-45s ${YELLOW}%s${RESET} (%s)\n" \
                "$service" "${active_state^^}" "$enabled_state"
            ;;
    esac
}

# =========================================================
# Header
# =========================================================

echo "=================================================="
echo " RwandaFitness - Production Status"
echo "=================================================="

echo "Server: $(hostname)"
echo "Date:   $(date -u '+%Y-%m-%d %H:%M:%S UTC')"

# =========================================================
# Infrastructure
# =========================================================

section "INFRASTRUCTURE"

service_status "$POSTGRESQL_SERVICE"
service_status "$NGINX_SERVICE"

# =========================================================
# Applications
# =========================================================

section "APPLICATIONS"

service_status "$BACKEND_SERVICE"
service_status "$FRONTEND_SERVICE"

# =========================================================
# Workers
# =========================================================

section "BACKGROUND WORKERS"

service_status "$NEWSLETTER_SERVICE"
service_status "$CONTESTS_SERVICE"

# =========================================================
# Maintenance
# =========================================================

section "MAINTENANCE"

service_status "$NEWSLETTER_CLEANUP_SERVICE"
service_status "$NEWSLETTER_CLEANUP_TIMER"

section "SCHEDULED TASKS"

systemctl list-timers --all --no-pager \
    "$NEWSLETTER_CLEANUP_TIMER"

echo
echo "Note: cleanup service may be inactive between runs."

# =========================================================
# PostgreSQL connectivity
# =========================================================

section "DATABASE CONNECTIVITY"

if command -v pg_isready >/dev/null 2>&1; then

    if pg_isready \
        -h "$POSTGRESQL_HOST" \
        -p "$POSTGRESQL_PORT"; then

        printf "${GREEN}PostgreSQL is accepting connections.${RESET}\n"

    else

        printf "${RED}PostgreSQL is unavailable.${RESET}\n"

    fi

else
    echo "pg_isready is not installed."
fi

# =========================================================
# Server resources
# =========================================================

section "CPU"

echo "Available CPU cores: $(nproc)"
uptime

section "MEMORY"

free -h

section "SWAP"

swapon --show

section "DISK"

df -h /

# =========================================================
# System updates
# =========================================================

section "SYSTEM REBOOT"

if [[ -f /var/run/reboot-required ]]; then

    printf "${YELLOW}System reboot required.${RESET}\n"

    if [[ -f /var/run/reboot-required.pkgs ]]; then
        cat /var/run/reboot-required.pkgs
    fi

else

    printf "${GREEN}No reboot required.${RESET}\n"

fi

# =========================================================
# End
# =========================================================

echo
echo "=================================================="
echo " Status report completed."
echo "=================================================="