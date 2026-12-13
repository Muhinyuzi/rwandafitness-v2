
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction

from contests.models import ContestReconciliationCursor


# =========================================================
# CONSTANTS
# =========================================================

Cursor = ContestReconciliationCursor

MAX_RECONCILIATION_BATCH_SIZE = 2000


# =========================================================
# VALIDATE RECONCILIATION SCOPE
# =========================================================

def validate_reconciliation_scope(
    scope: str,
) -> None:

    if (
        not isinstance(scope, str)
        or scope not in Cursor.Scope.values
    ):

        raise ValidationError(
            "Invalid reconciliation scope.",
            code="invalid_reconciliation_scope",
        )


# =========================================================
# VALIDATE BATCH SIZE
# =========================================================

def validate_reconciliation_batch_size(
    batch_size: int,
) -> None:

    if (
        type(batch_size) is not int
        or not 1 <= batch_size <= MAX_RECONCILIATION_BATCH_SIZE
    ):

        raise ValidationError(
            "Batch size must be an integer between 1 and 2000.",
            code="invalid_batch_size",
        )


# =========================================================
# LOCK RECONCILIATION CURSOR
# =========================================================

def get_locked_reconciliation_cursor(
    *,
    scope: str,
) -> Cursor:

    validate_reconciliation_scope(scope)

    if not transaction.get_connection().in_atomic_block:

        raise RuntimeError(
            "Reconciliation cursor locking requires "
            "an active transaction."
        )

    cursor, _ = (
        Cursor.objects
        .select_for_update()
        .get_or_create(
            scope=scope,
            defaults={
                "last_processed_id": 0,
            },
        )
    )

    return cursor


# =========================================================
# SELECT CIRCULAR RECONCILIATION BATCH
# =========================================================

@transaction.atomic
def get_reconciliation_batch_ids(
    queryset,
    *,
    scope: str,
    batch_size: int = 100,
) -> list[int]:

    # -----------------------------------------------------
    # VALIDATE INPUTS
    # -----------------------------------------------------

    validate_reconciliation_scope(
        scope,
    )

    validate_reconciliation_batch_size(
        batch_size,
    )

    # -----------------------------------------------------
    # LOCK PERSISTENT CURSOR
    # -----------------------------------------------------

    cursor = get_locked_reconciliation_cursor(
        scope=scope,
    )

    last_processed_id = cursor.last_processed_id

    # -----------------------------------------------------
    # PREPARE DETERMINISTIC QUERYSET
    # -----------------------------------------------------

    candidates = (
        queryset
        .order_by("pk")
        .values_list(
            "pk",
            flat=True,
        )
        .distinct()
    )

    # -----------------------------------------------------
    # SELECT NEXT BATCH
    # -----------------------------------------------------

    batch_ids = list(
        candidates.filter(
            pk__gt=last_processed_id,
        )[:batch_size]
    )

    # -----------------------------------------------------
    # WRAP AROUND WHEN THE END IS REACHED
    # -----------------------------------------------------

    if not batch_ids and last_processed_id > 0:

        batch_ids = list(
            candidates[:batch_size]
        )

    # -----------------------------------------------------
    # UPDATE PERSISTENT POSITION
    # -----------------------------------------------------

    next_cursor = (
        batch_ids[-1]
        if batch_ids
        else 0
    )

    if cursor.last_processed_id != next_cursor:

        cursor.last_processed_id = next_cursor

        cursor.save(
            update_fields=[
                "last_processed_id",
                "updated_at",
            ],
        )

    return batch_ids
