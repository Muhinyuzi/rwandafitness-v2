
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import (
    SimpleTestCase,
    TestCase,
    override_settings,
)

from contests.models import (
    ContestEvent,
    Winner,
)

from contests.services.statistics import (
    calculate_percentage,
    normalize_decimal,
    count_distinct_visitors,
    get_marketing_statistics,
    get_participation_statistics,
    get_prize_allocation_statistics,
    get_prize_statistics,
    get_sponsor_statistics,
    get_conversion_statistics,
    get_contest_statistics,
)

from .factories import (
    create_user,
    create_open_contest,
    create_completed_contest,
    create_contest_sponsor,
    create_eligible_participation,
    create_ineligible_participation,
    create_prize,
    create_draw,
    create_winner,
)


EventType = ContestEvent.EventType


# =========================================================
# DECIMAL AND PERCENTAGE HELPERS
# =========================================================

class StatisticsHelperTests(SimpleTestCase):

    def test_percentage_calculation(self):

        self.assertEqual(
            calculate_percentage(1, 4),
            Decimal("25.00"),
        )

        self.assertEqual(
            calculate_percentage(2, 3),
            Decimal("66.67"),
        )

    def test_percentage_zero_denominator(self):

        self.assertEqual(
            calculate_percentage(10, 0),
            Decimal("0.00"),
        )

    def test_percentage_negative_denominator(self):

        self.assertEqual(
            calculate_percentage(10, -1),
            Decimal("0.00"),
        )

    def test_percentage_can_exceed_one_hundred(self):

        self.assertEqual(
            calculate_percentage(5, 2),
            Decimal("250.00"),
        )

    def test_decimal_normalization(self):

        self.assertEqual(
            normalize_decimal(None),
            Decimal("0.00"),
        )

        self.assertEqual(
            normalize_decimal(Decimal("12.345")),
            Decimal("12.35"),
        )


# =========================================================
# SHARED TEST CASE
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
)
class StatisticsTestCase(TestCase):

    def setUp(self):

        self.contest = create_completed_contest()

        self.user = create_user()

    def make_event(
        self,
        event_type=EventType.VIEW,
        **overrides,
    ):

        kwargs = {
            "contest": self.contest,
            "event_type": event_type,
            "user": self.user,
            "session_key": "",
        }

        kwargs.update(overrides)

        return ContestEvent.objects.create(
            **kwargs,
        )

    def make_winner(
        self,
        *,
        prize,
        draw,
        status=Winner.Status.SELECTED,
        **overrides,
    ):

        participation = (
            create_eligible_participation(
                contest=draw.contest,
            )
        )

        kwargs = {
            "draw": draw,
            "prize": prize,
            "participation": participation,
            "status": status,
        }

        kwargs.update(overrides)

        return create_winner(**kwargs)


# =========================================================
# MARKETING STATISTICS
# =========================================================

class MarketingStatisticsTests(StatisticsTestCase):

    def test_empty_marketing_statistics(self):

        stats = get_marketing_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            stats,
            {
                "total_events": 0,
                "views": 0,
                "unique_viewers": 0,
                "starts": 0,
                "unique_starters": 0,
                "submission_events": 0,
                "shares": 0,
                "sponsor_clicks": 0,
                "unique_sponsor_visitors": 0,
            },
        )

    def test_authenticated_visitors_are_distinct(self):

        self.make_event()
        self.make_event()

        self.make_event(
            user=create_user(),
        )

        stats = get_marketing_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["views"], 3)

        self.assertEqual(
            stats["unique_viewers"],
            2,
        )

    def test_anonymous_visitors_are_distinct(self):

        for session_key in (
            "visitor-a",
            "visitor-a",
            "visitor-b",
        ):

            self.make_event(
                user=None,
                session_key=session_key,
            )

        stats = get_marketing_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["views"], 3)

        self.assertEqual(
            stats["unique_viewers"],
            2,
        )

    def test_authenticated_and_anonymous_identity(self):

        self.make_event(
            session_key="visitor-a",
        )

        self.make_event(
            session_key="visitor-b",
        )

        self.make_event(
            user=None,
            session_key="visitor-a",
        )

        stats = get_marketing_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["views"], 3)

        self.assertEqual(
            stats["unique_viewers"],
            2,
        )

        queryset = ContestEvent.objects.filter(
            contest=self.contest,
        )

        with self.assertNumQueries(1):

            self.assertEqual(
                count_distinct_visitors(queryset),
                2,
            )

    def test_marketing_event_categories(self):

        sponsor = create_contest_sponsor(
            contest=self.contest,
        ).sponsor

        self.make_event(EventType.VIEW)

        self.make_event(EventType.VIEW)

        self.make_event(EventType.START)

        self.make_event(EventType.START)

        self.make_event(EventType.SUBMIT)

        self.make_event(EventType.SHARE)

        self.make_event(
            EventType.SPONSOR_CLICK,
            sponsor=sponsor,
        )

        self.make_event(
            EventType.SPONSOR_CLICK,
            sponsor=sponsor,
        )

        stats = get_marketing_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            stats,
            {
                "total_events": 8,
                "views": 2,
                "unique_viewers": 1,
                "starts": 2,
                "unique_starters": 1,
                "submission_events": 1,
                "shares": 1,
                "sponsor_clicks": 2,
                "unique_sponsor_visitors": 1,
            },
        )

    def test_marketing_isolated_between_contests(self):

        other = create_open_contest()

        self.make_event()

        self.make_event(
            contest=other,
        )

        self.make_event(
            EventType.SHARE,
            contest=other,
        )

        stats = get_marketing_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["views"], 1)

        self.assertEqual(stats["shares"], 0)

        self.assertEqual(stats["total_events"], 1)

    def test_marketing_uses_one_query(self):

        for _ in range(10):

            self.make_event()

        with self.assertNumQueries(1):

            stats = get_marketing_statistics(
                contest=self.contest,
            )

        self.assertEqual(stats["views"], 10)

        self.assertEqual(
            stats["unique_viewers"],
            1,
        )


# =========================================================
# PARTICIPATION STATISTICS
# =========================================================

class ParticipationStatisticsTests(
    StatisticsTestCase,
):

    def test_empty_participation_statistics(self):

        stats = get_participation_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            stats,
            {
                "total_participants": 0,
                "eligible_participants": 0,
                "ineligible_participants": 0,
                "eligibility_rate": Decimal("0.00"),
                "average_score": Decimal("0.00"),
                "average_score_percentage": (
                    Decimal("0.00")
                ),
                "perfect_scores": 0,
            },
        )

    def test_participation_counts_and_averages(self):

        create_eligible_participation(
            contest=self.contest,
        )

        create_eligible_participation(
            contest=self.contest,
        )

        create_ineligible_participation(
            contest=self.contest,
        )

        stats = get_participation_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            stats["total_participants"],
            3,
        )

        self.assertEqual(
            stats["eligible_participants"],
            2,
        )

        self.assertEqual(
            stats["ineligible_participants"],
            1,
        )

        self.assertEqual(
            stats["eligibility_rate"],
            Decimal("66.67"),
        )

        self.assertEqual(
            stats["average_score"],
            Decimal("4.00"),
        )

        self.assertEqual(
            stats["average_score_percentage"],
            Decimal("80.00"),
        )

        self.assertEqual(
            stats["perfect_scores"],
            2,
        )

    def test_participation_statistics_are_isolated(self):

        create_eligible_participation(
            contest=self.contest,
        )

        create_ineligible_participation(
            contest=create_completed_contest(),
        )

        stats = get_participation_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            stats["total_participants"],
            1,
        )

        self.assertEqual(
            stats["eligibility_rate"],
            Decimal("100.00"),
        )


# =========================================================
# PRIZE STATISTICS
# =========================================================

class PrizeStatisticsTests(StatisticsTestCase):

    def test_empty_prize_statistics(self):

        stats = get_prize_statistics(
            contest=self.contest,
        )

        for field in (
            "prize_types",
            "total_prizes",
            "unvalued_prizes",
            "total_winner_records",
            "active_winners",
            "selected_winners",
            "contacted_winners",
            "confirmed_winners",
            "delivered_prizes",
            "disqualified_winners",
            "unassigned_prizes",
            "overallocated_prizes",
            "pending_delivery",
        ):

            with self.subTest(field=field):

                self.assertEqual(stats[field], 0)

        self.assertEqual(
            stats["total_estimated_value"],
            Decimal("0.00"),
        )

        self.assertEqual(
            stats["delivery_rate"],
            Decimal("0.00"),
        )

        self.assertEqual(stats["currency"], "RWF")

    def test_prize_quantities_and_values(self):

        create_prize(
            contest=self.contest,
            quantity=2,
            estimated_value=Decimal("30000.00"),
        )

        create_prize(
            contest=self.contest,
            quantity=3,
            estimated_value=Decimal("10000.00"),
        )

        create_prize(
            contest=self.contest,
            quantity=4,
            estimated_value=None,
        )

        stats = get_prize_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["prize_types"], 3)

        self.assertEqual(stats["total_prizes"], 9)

        self.assertEqual(
            stats["total_estimated_value"],
            Decimal("90000.00"),
        )

        self.assertEqual(
            stats["unvalued_prizes"],
            4,
        )

        self.assertEqual(
            stats["unassigned_prizes"],
            9,
        )

    def test_winner_status_statistics(self):

        prize = create_prize(
            contest=self.contest,
            quantity=5,
        )

        draw = create_draw(
            contest=self.contest,
        )

        for status in (
            Winner.Status.SELECTED,
            Winner.Status.CONTACTED,
            Winner.Status.CONFIRMED,
            Winner.Status.DELIVERED,
            Winner.Status.DISQUALIFIED,
        ):

            self.make_winner(
                prize=prize,
                draw=draw,
                status=status,
            )

        stats = get_prize_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            stats["total_winner_records"],
            5,
        )

        self.assertEqual(stats["active_winners"], 4)

        self.assertEqual(stats["selected_winners"], 1)

        self.assertEqual(stats["contacted_winners"], 1)

        self.assertEqual(stats["confirmed_winners"], 1)

        self.assertEqual(stats["delivered_prizes"], 1)

        self.assertEqual(
            stats["disqualified_winners"],
            1,
        )

        self.assertEqual(stats["pending_delivery"], 3)

        self.assertEqual(
            stats["delivery_rate"],
            Decimal("25.00"),
        )

        self.assertEqual(stats["unassigned_prizes"], 1)

        self.assertEqual(
            stats["overallocated_prizes"],
            0,
        )

    def test_overallocation_is_not_hidden_by_other_prizes(self):

        first_prize = create_prize(
            contest=self.contest,
            quantity=2,
        )

        second_prize = create_prize(
            contest=self.contest,
            quantity=3,
        )

        draw = create_draw(
            contest=self.contest,
        )

        for _ in range(3):

            self.make_winner(
                prize=first_prize,
                draw=draw,
            )

        for _ in range(2):

            self.make_winner(
                prize=second_prize,
                draw=draw,
            )

        allocation = get_prize_allocation_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            allocation,
            {
                "unassigned_prizes": 1,
                "overallocated_prizes": 1,
            },
        )

        stats = get_prize_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["total_prizes"], 5)

        self.assertEqual(stats["active_winners"], 5)

        self.assertEqual(stats["unassigned_prizes"], 1)

        self.assertEqual(
            stats["overallocated_prizes"],
            1,
        )

    def test_disqualified_winners_do_not_consume_prizes(self):

        prize = create_prize(
            contest=self.contest,
            quantity=1,
        )

        draw = create_draw(
            contest=self.contest,
        )

        self.make_winner(
            prize=prize,
            draw=draw,
            status=Winner.Status.DISQUALIFIED,
        )

        stats = get_prize_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["active_winners"], 0)

        self.assertEqual(stats["unassigned_prizes"], 1)

        self.assertEqual(
            stats["overallocated_prizes"],
            0,
        )

    def test_prize_statistics_are_isolated(self):

        create_prize(
            contest=self.contest,
            quantity=2,
        )

        other = create_completed_contest()

        foreign_prize = create_prize(
            contest=other,
            quantity=10,
        )

        self.make_winner(
            prize=foreign_prize,
            draw=create_draw(contest=other),
            status=Winner.Status.DELIVERED,
        )

        stats = get_prize_statistics(
            contest=self.contest,
        )

        self.assertEqual(stats["total_prizes"], 2)

        self.assertEqual(stats["active_winners"], 0)

        self.assertEqual(stats["delivered_prizes"], 0)

        self.assertEqual(stats["unassigned_prizes"], 2)


# =========================================================
# SPONSOR STATISTICS
# =========================================================

class SponsorStatisticsTests(StatisticsTestCase):

    def test_no_sponsors(self):

        with self.assertNumQueries(1):

            stats = get_sponsor_statistics(
                contest=self.contest,
            )

        self.assertEqual(stats, [])

    def test_sponsor_clicks_and_unique_visitors(self):

        first = create_contest_sponsor(
            contest=self.contest,
        ).sponsor

        second = create_contest_sponsor(
            contest=self.contest,
        ).sponsor

        for _ in range(3):

            self.make_event(
                EventType.SPONSOR_CLICK,
                sponsor=first,
            )

        for _ in range(2):

            self.make_event(
                EventType.SPONSOR_CLICK,
                sponsor=first,
                user=None,
                session_key="visitor-a",
            )

        self.make_event(
            EventType.SPONSOR_CLICK,
            sponsor=second,
        )

        stats = {
            row["sponsor_id"]: row

            for row in get_sponsor_statistics(
                contest=self.contest,
            )
        }

        self.assertEqual(
            stats[first.pk]["total_clicks"],
            5,
        )

        self.assertEqual(
            stats[first.pk]["unique_visitors"],
            2,
        )

        self.assertEqual(
            stats[second.pk]["total_clicks"],
            1,
        )

        self.assertEqual(
            stats[second.pk]["unique_visitors"],
            1,
        )

        marketing = get_marketing_statistics(
            contest=self.contest,
        )

        self.assertEqual(
            marketing["sponsor_clicks"],
            6,
        )

        self.assertEqual(
            marketing["unique_sponsor_visitors"],
            2,
        )

    def test_sponsor_prize_values_and_deliveries(self):

        sponsor = create_contest_sponsor(
            contest=self.contest,
        ).sponsor

        prize = create_prize(
            contest=self.contest,
            sponsor=sponsor,
            quantity=3,
            estimated_value=Decimal("20000.00"),
        )

        create_prize(
            contest=self.contest,
            sponsor=sponsor,
            quantity=2,
            estimated_value=None,
        )

        create_prize(
            contest=self.contest,
            quantity=10,
            estimated_value=Decimal("50000.00"),
        )

        draw = create_draw(
            contest=self.contest,
        )

        self.make_winner(
            prize=prize,
            draw=draw,
            status=Winner.Status.DELIVERED,
        )

        self.make_winner(
            prize=prize,
            draw=draw,
            status=Winner.Status.CONFIRMED,
        )

        stats = get_sponsor_statistics(
            contest=self.contest,
        )[0]

        self.assertEqual(
            stats["sponsor_id"],
            sponsor.pk,
        )

        self.assertEqual(stats["prize_types"], 2)

        self.assertEqual(stats["total_prizes"], 5)

        self.assertEqual(
            stats["total_estimated_value"],
            Decimal("60000.00"),
        )

        self.assertEqual(stats["unvalued_prizes"], 2)

        self.assertEqual(stats["delivered_prizes"], 1)

        self.assertEqual(stats["currency"], "RWF")

    def test_inactive_sponsor_history_is_preserved(self):

        sponsor = create_contest_sponsor(
            contest=self.contest,
        ).sponsor

        self.make_event(
            EventType.SPONSOR_CLICK,
            sponsor=sponsor,
        )

        sponsor.is_active = False

        sponsor.save(
            update_fields=["is_active"],
        )

        stats = get_sponsor_statistics(
            contest=self.contest,
        )

        self.assertEqual(len(stats), 1)

        self.assertFalse(stats[0]["is_active"])

        self.assertEqual(stats[0]["total_clicks"], 1)

        self.assertEqual(stats[0]["unique_visitors"], 1)

    def test_shared_sponsor_statistics_are_isolated(self):

        sponsor = create_contest_sponsor(
            contest=self.contest,
        ).sponsor

        other = create_completed_contest()

        create_contest_sponsor(
            contest=other,
            sponsor=sponsor,
        )

        self.make_event(
            EventType.SPONSOR_CLICK,
            sponsor=sponsor,
        )

        for _ in range(5):

            self.make_event(
                EventType.SPONSOR_CLICK,
                contest=other,
                sponsor=sponsor,
            )

        create_prize(
            contest=self.contest,
            sponsor=sponsor,
            quantity=2,
            estimated_value=Decimal("10000.00"),
        )

        foreign_prize = create_prize(
            contest=other,
            sponsor=sponsor,
            quantity=5,
            estimated_value=Decimal("90000.00"),
        )

        self.make_winner(
            prize=foreign_prize,
            draw=create_draw(contest=other),
            status=Winner.Status.DELIVERED,
        )

        stats = get_sponsor_statistics(
            contest=self.contest,
        )[0]

        self.assertEqual(stats["total_clicks"], 1)

        self.assertEqual(stats["total_prizes"], 2)

        self.assertEqual(
            stats["total_estimated_value"],
            Decimal("20000.00"),
        )

        self.assertEqual(stats["delivered_prizes"], 0)

    def test_sponsor_query_count_is_constant(self):

        create_contest_sponsor(
            contest=self.contest,
        )

        with self.assertNumQueries(4):

            stats = get_sponsor_statistics(
                contest=self.contest,
            )

        self.assertEqual(len(stats), 1)

        for _ in range(9):

            create_contest_sponsor(
                contest=self.contest,
            )

        with self.assertNumQueries(4):

            stats = get_sponsor_statistics(
                contest=self.contest,
            )

        self.assertEqual(len(stats), 10)

        for row in stats:

            self.assertEqual(row["total_clicks"], 0)

            self.assertEqual(row["unique_visitors"], 0)

            self.assertEqual(row["prize_types"], 0)

            self.assertEqual(row["total_prizes"], 0)

            self.assertEqual(row["unvalued_prizes"], 0)

            self.assertEqual(row["delivered_prizes"], 0)

            self.assertEqual(
                row["total_estimated_value"],
                Decimal("0.00"),
            )


# =========================================================
# CONVERSION STATISTICS
# =========================================================

class ConversionStatisticsTests(SimpleTestCase):

    def test_conversion_ratios(self):

        stats = get_conversion_statistics(
            marketing={
                "views": 100,
                "starts": 40,
                "sponsor_clicks": 25,
                "shares": 10,
            },
            participation={
                "total_participants": 20,
            },
        )

        self.assertEqual(
            stats,
            {
                "starts_to_views_ratio": (
                    Decimal("40.00")
                ),
                "participants_to_views_ratio": (
                    Decimal("20.00")
                ),
                "participants_to_starts_ratio": (
                    Decimal("50.00")
                ),
                "sponsor_clicks_to_views_ratio": (
                    Decimal("25.00")
                ),
                "shares_to_views_ratio": (
                    Decimal("10.00")
                ),
            },
        )

    def test_conversion_without_views_or_starts(self):

        stats = get_conversion_statistics(
            marketing={
                "views": 0,
                "starts": 0,
                "sponsor_clicks": 5,
                "shares": 2,
            },
            participation={
                "total_participants": 3,
            },
        )

        for field, value in stats.items():

            with self.subTest(field=field):

                self.assertEqual(
                    value,
                    Decimal("0.00"),
                )


# =========================================================
# COMPLETE STATISTICS
# =========================================================

class CompleteStatisticsTests(StatisticsTestCase):

    def test_complete_statistics_contract(self):

        stats = get_contest_statistics(
            contest_id=self.contest.pk,
        )

        self.assertEqual(
            set(stats),
            {
                "contest",
                "marketing",
                "participation",
                "prizes",
                "conversion",
                "sponsors",
            },
        )

        self.assertEqual(
            stats["contest"]["id"],
            self.contest.pk,
        )

        self.assertEqual(
            stats["contest"]["slug"],
            self.contest.slug,
        )

        self.assertEqual(
            stats["contest"]["status"],
            self.contest.status,
        )

    def test_missing_contest_is_rejected(self):

        with self.assertRaises(
            ValidationError,
        ) as context:

            get_contest_statistics(
                contest_id=999999,
            )

        self.assertEqual(
            context.exception.code,
            "contest_not_found",
        )
