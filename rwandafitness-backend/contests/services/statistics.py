
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db.models import (
    Avg,
    Count,
    Q,
    Sum,
    F,
    DecimalField,
    ExpressionWrapper,
)

from contests.models import (
    Contest,
    ContestEvent,
    ContestSponsor,
    Participation,
    Prize,
    Winner,
)


# =========================================================
# PERCENTAGE HELPERS
# =========================================================

def calculate_percentage(
    numerator: int,
    denominator: int,
) -> Decimal:

    if denominator <= 0:

        return Decimal("0.00")

    return (
        Decimal(numerator)
        * Decimal("100")
        / Decimal(denominator)
    ).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def normalize_decimal(value) -> Decimal:

    if value is None:

        return Decimal("0.00")

    return Decimal(value).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


# =========================================================
# RETRIEVE CONTEST
# =========================================================

def get_statistics_contest(
    contest_id: int,
) -> Contest:

    try:

        return Contest.objects.get(
            pk=contest_id,
        )

    except Contest.DoesNotExist:

        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        )


# =========================================================
# DISTINCT TRACKED VISITORS
# =========================================================

def count_distinct_visitors(queryset) -> int:

    counts = queryset.aggregate(

        authenticated_count=Count(
            "user_id",
            distinct=True,
            filter=Q(
                user__isnull=False,
            ),
        ),

        anonymous_count=Count(
            "session_key",
            distinct=True,
            filter=(
                Q(user__isnull=True)
                & ~Q(session_key="")
            ),
        ),
    )

    return (
        counts["authenticated_count"]
        + counts["anonymous_count"]
    )


# =========================================================
# PRIZE VALUE EXPRESSION
# =========================================================

def get_prize_value_expression():

    return ExpressionWrapper(
        F("quantity") * F("estimated_value"),
        output_field=DecimalField(
            max_digits=24,
            decimal_places=2,
        ),
    )


# =========================================================
# MARKETING STATISTICS
# =========================================================

def get_marketing_statistics(
    *,
    contest: Contest,
) -> dict:

    events = ContestEvent.objects.filter(
        contest=contest,
    )

    view_filter = Q(
        event_type=ContestEvent.EventType.VIEW,
    )

    start_filter = Q(
        event_type=ContestEvent.EventType.START,
    )

    sponsor_click_filter = Q(
        event_type=ContestEvent.EventType.SPONSOR_CLICK,
    )

    authenticated_filter = Q(
        user__isnull=False,
    )

    anonymous_filter = (
        Q(user__isnull=True)
        & ~Q(session_key="")
    )

    counts = events.aggregate(

        views=Count(
            "id",
            filter=view_filter,
        ),

        starts=Count(
            "id",
            filter=start_filter,
        ),

        submissions=Count(
            "id",
            filter=Q(
                event_type=ContestEvent.EventType.SUBMIT,
            ),
        ),

        shares=Count(
            "id",
            filter=Q(
                event_type=ContestEvent.EventType.SHARE,
            ),
        ),

        sponsor_clicks=Count(
            "id",
            filter=sponsor_click_filter,
        ),

        authenticated_viewers=Count(
            "user_id",
            distinct=True,
            filter=(
                view_filter
                & authenticated_filter
            ),
        ),

        anonymous_viewers=Count(
            "session_key",
            distinct=True,
            filter=(
                view_filter
                & anonymous_filter
            ),
        ),

        authenticated_starters=Count(
            "user_id",
            distinct=True,
            filter=(
                start_filter
                & authenticated_filter
            ),
        ),

        anonymous_starters=Count(
            "session_key",
            distinct=True,
            filter=(
                start_filter
                & anonymous_filter
            ),
        ),

        authenticated_sponsor_visitors=Count(
            "user_id",
            distinct=True,
            filter=(
                sponsor_click_filter
                & authenticated_filter
            ),
        ),

        anonymous_sponsor_visitors=Count(
            "session_key",
            distinct=True,
            filter=(
                sponsor_click_filter
                & anonymous_filter
            ),
        ),
    )

    return {
        "total_events": (
            counts["views"]
            + counts["starts"]
            + counts["submissions"]
            + counts["shares"]
            + counts["sponsor_clicks"]
        ),

        "views": counts["views"],

        "unique_viewers": (
            counts["authenticated_viewers"]
            + counts["anonymous_viewers"]
        ),

        "starts": counts["starts"],

        "unique_starters": (
            counts["authenticated_starters"]
            + counts["anonymous_starters"]
        ),

        "submission_events": counts["submissions"],

        "shares": counts["shares"],

        "sponsor_clicks": counts["sponsor_clicks"],

        "unique_sponsor_visitors": (
            counts["authenticated_sponsor_visitors"]
            + counts["anonymous_sponsor_visitors"]
        ),
    }


# =========================================================
# PARTICIPATION STATISTICS
# =========================================================

def get_participation_statistics(
    *,
    contest: Contest,
) -> dict:

    participations = Participation.objects.filter(
        contest=contest,
    )

    counts = participations.aggregate(

        total_participants=Count("id"),

        eligible_participants=Count(
            "id",
            filter=Q(
                is_eligible=True,
                accepted_rules=True,
            ),
        ),

        average_score=Avg(
            "score",
        ),

        average_score_percentage=Avg(
            "score_percentage",
        ),

        perfect_scores=Count(
            "id",
            filter=Q(
                score=F("maximum_score"),
                maximum_score__gt=0,
            ),
        ),
    )

    total = counts["total_participants"]

    eligible = counts["eligible_participants"]

    return {
        "total_participants": total,

        "eligible_participants": eligible,

        "ineligible_participants": (
            total - eligible
        ),

        "eligibility_rate": calculate_percentage(
            eligible,
            total,
        ),

        "average_score": normalize_decimal(
            counts["average_score"],
        ),

        "average_score_percentage": normalize_decimal(
            counts["average_score_percentage"],
        ),

        "perfect_scores": counts["perfect_scores"],
    }


# =========================================================
# PRIZE ALLOCATION STATISTICS
# =========================================================

def get_prize_allocation_statistics(
    *,
    contest: Contest,
) -> dict:

    prize_quantities = dict(
        Prize.objects
        .filter(
            contest=contest,
        )
        .values_list(
            "id",
            "quantity",
        )
    )

    active_winner_counts = {
        row["prize_id"]: row["active_winners"]

        for row in (
            Winner.objects
            .filter(
                draw__contest=contest,
                participation__contest=contest,
                prize__contest=contest,
            )
            .exclude(
                status=Winner.Status.DISQUALIFIED,
            )
            .order_by()
            .values(
                "prize_id",
            )
            .annotate(
                active_winners=Count("id"),
            )
        )
    }

    unassigned_prizes = 0

    overallocated_prizes = 0

    for prize_id, quantity in prize_quantities.items():

        allocated = active_winner_counts.get(
            prize_id,
            0,
        )

        unassigned_prizes += max(
            quantity - allocated,
            0,
        )

        overallocated_prizes += max(
            allocated - quantity,
            0,
        )

    return {
        "unassigned_prizes": unassigned_prizes,

        "overallocated_prizes": overallocated_prizes,
    }


# =========================================================
# PRIZE STATISTICS
# =========================================================

def get_prize_statistics(
    *,
    contest: Contest,
) -> dict:

    prizes = Prize.objects.filter(
        contest=contest,
    )

    totals = prizes.aggregate(

        prize_types=Count("id"),

        total_prizes=Sum("quantity"),

        total_estimated_value=Sum(
            get_prize_value_expression(),
        ),

        unvalued_prizes=Sum(
            "quantity",
            filter=Q(
                estimated_value__isnull=True,
            ),
        ),
    )

    winners = Winner.objects.filter(
        draw__contest=contest,
        participation__contest=contest,
        prize__contest=contest,
    )

    winner_counts = winners.aggregate(

        total_winner_records=Count("id"),

        active_winners=Count(
            "id",
            filter=~Q(
                status=Winner.Status.DISQUALIFIED,
            ),
        ),

        selected_winners=Count(
            "id",
            filter=Q(
                status=Winner.Status.SELECTED,
            ),
        ),

        contacted_winners=Count(
            "id",
            filter=Q(
                status=Winner.Status.CONTACTED,
            ),
        ),

        confirmed_winners=Count(
            "id",
            filter=Q(
                status=Winner.Status.CONFIRMED,
            ),
        ),

        delivered_prizes=Count(
            "id",
            filter=Q(
                status=Winner.Status.DELIVERED,
            ),
        ),

        disqualified_winners=Count(
            "id",
            filter=Q(
                status=Winner.Status.DISQUALIFIED,
            ),
        ),
    )

    allocation = get_prize_allocation_statistics(
        contest=contest,
    )

    total_prizes = totals["total_prizes"] or 0

    active_winners = winner_counts["active_winners"]

    delivered = winner_counts["delivered_prizes"]

    return {
        "prize_types": totals["prize_types"],

        "total_prizes": total_prizes,

        "total_estimated_value": normalize_decimal(
            totals["total_estimated_value"],
        ),

        "unvalued_prizes": (
            totals["unvalued_prizes"] or 0
        ),

        "currency": "RWF",

        **winner_counts,

        **allocation,

        "pending_delivery": (
            active_winners - delivered
        ),

        "delivery_rate": calculate_percentage(
            delivered,
            active_winners,
        ),
    }


# =========================================================
# SPONSOR STATISTICS
# =========================================================

def get_sponsor_statistics(
    *,
    contest: Contest,
) -> list[dict]:

    # -----------------------------------------------------
    # QUERY 1: RETRIEVE ALL CONTEST SPONSORS
    # -----------------------------------------------------

    contest_sponsors = list(
        ContestSponsor.objects
        .filter(
            contest=contest,
        )
        .select_related(
            "sponsor",
            "sponsor__gym",
            "sponsor__coach",
            "sponsor__coach__user",
        )
        .order_by(
            "display_order",
            "id",
        )
    )

    if not contest_sponsors:

        return []

    sponsor_ids = [
        contest_sponsor.sponsor_id
        for contest_sponsor in contest_sponsors
    ]

    # -----------------------------------------------------
    # QUERY 2: GROUP CLICK STATISTICS BY SPONSOR
    # -----------------------------------------------------

    click_statistics = {
        row["sponsor_id"]: row

        for row in (
            ContestEvent.objects
            .filter(
                contest=contest,
                sponsor_id__in=sponsor_ids,
                event_type=(
                    ContestEvent.EventType.SPONSOR_CLICK
                ),
            )
            .order_by()
            .values(
                "sponsor_id",
            )
            .annotate(

                total_clicks=Count(
                    "id",
                ),

                authenticated_visitors=Count(
                    "user_id",
                    distinct=True,
                    filter=Q(
                        user__isnull=False,
                    ),
                ),

                anonymous_visitors=Count(
                    "session_key",
                    distinct=True,
                    filter=(
                        Q(user__isnull=True)
                        & ~Q(session_key="")
                    ),
                ),
            )
        )
    }

    # -----------------------------------------------------
    # QUERY 3: GROUP PRIZE STATISTICS BY SPONSOR
    # -----------------------------------------------------

    prize_statistics = {
        row["sponsor_id"]: row

        for row in (
            Prize.objects
            .filter(
                contest=contest,
                sponsor_id__in=sponsor_ids,
            )
            .order_by()
            .values(
                "sponsor_id",
            )
            .annotate(

                prize_types=Count(
                    "id",
                ),

                total_prizes=Sum(
                    "quantity",
                ),

                total_estimated_value=Sum(
                    get_prize_value_expression(),
                ),

                unvalued_prizes=Sum(
                    "quantity",
                    filter=Q(
                        estimated_value__isnull=True,
                    ),
                ),
            )
        )
    }

    # -----------------------------------------------------
    # QUERY 4: GROUP DELIVERED PRIZES BY SPONSOR
    # -----------------------------------------------------

    delivery_statistics = {
        row["prize__sponsor_id"]: row["delivered_prizes"]

        for row in (
            Winner.objects
            .filter(
                draw__contest=contest,
                participation__contest=contest,
                prize__contest=contest,
                prize__sponsor_id__in=sponsor_ids,
                status=Winner.Status.DELIVERED,
            )
            .order_by()
            .values(
                "prize__sponsor_id",
            )
            .annotate(
                delivered_prizes=Count("id"),
            )
        )
    }

    # -----------------------------------------------------
    # BUILD SPONSOR STATISTICS
    # -----------------------------------------------------

    results = []

    for contest_sponsor in contest_sponsors:

        sponsor = contest_sponsor.sponsor

        clicks = click_statistics.get(
            sponsor.pk,
            {},
        )

        prizes = prize_statistics.get(
            sponsor.pk,
            {},
        )

        delivered_prizes = delivery_statistics.get(
            sponsor.pk,
            0,
        )

        unique_visitors = (
            clicks.get(
                "authenticated_visitors",
                0,
            )
            + clicks.get(
                "anonymous_visitors",
                0,
            )
        )

        results.append({
            "sponsor_id": sponsor.pk,

            "sponsor_name": sponsor.display_name,

            "sponsor_type": sponsor.sponsor_type,

            "role": contest_sponsor.role,

            "is_active": sponsor.is_active,

            "total_clicks": clicks.get(
                "total_clicks",
                0,
            ),

            "unique_visitors": unique_visitors,

            "prize_types": prizes.get(
                "prize_types",
                0,
            ),

            "total_prizes": (
                prizes.get("total_prizes") or 0
            ),

            "total_estimated_value": normalize_decimal(
                prizes.get("total_estimated_value"),
            ),

            "unvalued_prizes": (
                prizes.get("unvalued_prizes") or 0
            ),

            "delivered_prizes": delivered_prizes,

            "currency": "RWF",
        })

    return results


# =========================================================
# CONVERSION STATISTICS
# =========================================================

def get_conversion_statistics(
    *,
    marketing: dict,
    participation: dict,
) -> dict:

    views = marketing["views"]

    starts = marketing["starts"]

    participants = participation[
        "total_participants"
    ]

    sponsor_clicks = marketing[
        "sponsor_clicks"
    ]

    shares = marketing["shares"]

    return {
        "starts_to_views_ratio": calculate_percentage(
            starts,
            views,
        ),

        "participants_to_views_ratio": (
            calculate_percentage(
                participants,
                views,
            )
        ),

        "participants_to_starts_ratio": (
            calculate_percentage(
                participants,
                starts,
            )
        ),

        "sponsor_clicks_to_views_ratio": (
            calculate_percentage(
                sponsor_clicks,
                views,
            )
        ),

        "shares_to_views_ratio": calculate_percentage(
            shares,
            views,
        ),
    }


# =========================================================
# COMPLETE CONTEST STATISTICS
# =========================================================

def get_contest_statistics(
    *,
    contest_id: int,
) -> dict:

    contest = get_statistics_contest(
        contest_id,
    )

    marketing = get_marketing_statistics(
        contest=contest,
    )

    participation = get_participation_statistics(
        contest=contest,
    )

    prizes = get_prize_statistics(
        contest=contest,
    )

    sponsors = get_sponsor_statistics(
        contest=contest,
    )

    conversion = get_conversion_statistics(
        marketing=marketing,
        participation=participation,
    )

    return {
        "contest": {
            "id": contest.pk,
            "title": contest.title,
            "slug": contest.slug,
            "status": contest.status,
            "contest_type": contest.contest_type,
            "starts_at": contest.starts_at,
            "ends_at": contest.ends_at,
            "draw_at": contest.draw_at,
        },

        "marketing": marketing,

        "participation": participation,

        "prizes": prizes,

        "conversion": conversion,

        "sponsors": sponsors,
    }
