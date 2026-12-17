
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contests.models import (
    Contest,
    ContestEvent,
    ContestSponsor,
    Participation,
)


# =========================================================
# EVENT CONFIGURATION
# =========================================================

CLIENT_EVENT_TYPES = frozenset({
    ContestEvent.EventType.VIEW,
    ContestEvent.EventType.START,
    ContestEvent.EventType.SHARE,
    ContestEvent.EventType.SPONSOR_CLICK,
})


PUBLIC_CONTEST_STATUSES = (
    Contest.Status.PUBLISHED,
    Contest.Status.CLOSED,
    Contest.Status.COMPLETED,
)


# =========================================================
# NORMALIZE USER
# =========================================================

def normalize_event_user(user):

    if user is None:

        return None

    if not user.is_authenticated:

        return None

    if not user.is_active:

        raise ValidationError(
            "Inactive accounts cannot register events.",
            code="inactive_account",
        )

    return user


# =========================================================
# NORMALIZE SESSION KEY
# =========================================================

def normalize_session_key(
    session_key: str = "",
) -> str:

    if session_key is None:

        return ""

    if not isinstance(session_key, str):

        raise ValidationError(
            "Invalid session key.",
            code="invalid_session_key",
        )

    session_key = session_key.strip()

    if len(session_key) > 64:

        raise ValidationError(
            "The session key cannot exceed 64 characters.",
            code="invalid_session_key",
        )

    return session_key


# =========================================================
# VALIDATE CLIENT EVENT TYPE
# =========================================================

def validate_client_event_type(
    event_type: str,
) -> None:

    if (
        not isinstance(event_type, str)
        or event_type not in CLIENT_EVENT_TYPES
    ):

        raise ValidationError(
            "This event type cannot be registered "
            "by the client.",
            code="invalid_event_type",
        )


# =========================================================
# RETRIEVE PUBLIC CONTEST
# =========================================================

def get_event_contest(
    contest_id: int,
) -> Contest:

    try:

        return Contest.objects.get(
            pk=contest_id,
            status__in=PUBLIC_CONTEST_STATUSES,
        )

    except Contest.DoesNotExist:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        )


# =========================================================
# VALIDATE CONTEST EVENT
# =========================================================

def validate_contest_event(
    *,
    contest: Contest,
    event_type: str,
) -> None:

    if event_type == ContestEvent.EventType.START:

        now = timezone.now()

        if (
            contest.status != Contest.Status.PUBLISHED
            or now < contest.starts_at
            or now >= contest.ends_at
        ):

            raise ValidationError(
                "This contest is not accepting "
                "participations.",
                code="contest_not_open",
            )


# =========================================================
# VALIDATE EVENT SPONSOR
# =========================================================

def get_event_sponsor(
    *,
    contest: Contest,
    event_type: str,
    sponsor_id: int | None = None,
):

    if event_type != ContestEvent.EventType.SPONSOR_CLICK:

        if sponsor_id is not None:

            raise ValidationError(
                "A sponsor is only allowed for "
                "sponsor click events.",
                code="unexpected_sponsor",
            )

        return None

    if sponsor_id is None:

        raise ValidationError(
            "A sponsor is required for sponsor click events.",
            code="sponsor_required",
        )

    # -----------------------------------------------------
    # VALIDATE SPONSOR IDENTIFIER
    # -----------------------------------------------------

    if (
        type(sponsor_id) is not int
        or sponsor_id <= 0
    ):

        raise ValidationError(
            "Invalid sponsor identifier.",
            code="invalid_sponsor_id",
        )

    # -----------------------------------------------------
    # VERIFY ACTIVE CONTEST SPONSOR
    # -----------------------------------------------------

    contest_sponsor = (
        ContestSponsor.objects
        .select_related(
            "sponsor",
        )
        .filter(
            contest=contest,
            sponsor_id=sponsor_id,
            sponsor__is_active=True,
        )
        .first()
    )

    if contest_sponsor is None:

        raise ValidationError(
            "This sponsor is not available "
            "for the specified contest.",
            code="invalid_contest_sponsor",
        )

    return contest_sponsor.sponsor


# =========================================================
# REGISTER CLIENT EVENT
# =========================================================

@transaction.atomic
def register_contest_event(
    *,
    contest_id: int,
    event_type: str,
    user=None,
    sponsor_id: int | None = None,
    session_key: str = "",
) -> ContestEvent:

    # -----------------------------------------------------
    # VALIDATE EVENT TYPE
    # -----------------------------------------------------

    validate_client_event_type(
        event_type,
    )

    # -----------------------------------------------------
    # NORMALIZE EVENT IDENTITY
    # -----------------------------------------------------

    user = normalize_event_user(
        user,
    )

    session_key = normalize_session_key(
        session_key,
    )

    if user is None and not session_key:

        raise ValidationError(
            "An anonymous event requires "
            "a session identifier.",
            code="session_required",
        )

    # -----------------------------------------------------
    # RETRIEVE CONTEST
    # -----------------------------------------------------

    contest = get_event_contest(
        contest_id,
    )

    # -----------------------------------------------------
    # VALIDATE CONTEST EVENT
    # -----------------------------------------------------

    validate_contest_event(
        contest=contest,
        event_type=event_type,
    )

    # -----------------------------------------------------
    # VALIDATE SPONSOR
    # -----------------------------------------------------

    sponsor = get_event_sponsor(
        contest=contest,
        event_type=event_type,
        sponsor_id=sponsor_id,
    )

    # -----------------------------------------------------
    # CREATE EVENT
    # -----------------------------------------------------

    return ContestEvent.objects.create(
        contest=contest,
        event_type=event_type,
        user=user,
        sponsor=sponsor,
        session_key=session_key,
    )


# =========================================================
# REGISTER SUCCESSFUL PARTICIPATION
# =========================================================

@transaction.atomic
def register_submission_event(
    *,
    participation: Participation,
) -> ContestEvent:

    if not participation.pk:

        raise ValidationError(
            "The participation must be saved.",
            code="participation_not_saved",
        )

    try:

        participation = (
            Participation.objects
            .select_for_update()
            .get(
                pk=participation.pk,
            )
        )

    except Participation.DoesNotExist:

        raise ValidationError(
            "Participation not found.",
            code="participation_not_found",
        )

    if not participation.accepted_rules:

        raise ValidationError(
            "The contest rules were not accepted.",
            code="rules_not_accepted",
        )

    # -----------------------------------------------------
    # PREVENT DUPLICATE SUBMISSION EVENTS
    # -----------------------------------------------------

    existing_event = (
        ContestEvent.objects
        .filter(
            contest_id=participation.contest_id,
            user_id=participation.user_id,
            event_type=ContestEvent.EventType.SUBMIT,
        )
        .order_by(
            "id",
        )
        .first()
    )

    if existing_event is not None:

        return existing_event

    # -----------------------------------------------------
    # CREATE TRUSTED SERVER EVENT
    # -----------------------------------------------------

    return ContestEvent.objects.create(
        contest_id=participation.contest_id,
        user_id=participation.user_id,
        event_type=ContestEvent.EventType.SUBMIT,
        sponsor=None,
        session_key="",
    )
