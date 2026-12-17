from collections import Counter
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import (
    AnonymousUser,
    Permission,
)
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from contests.models import (
    Contest,
    ContestDraw,
    Winner,
)

from contests.services.draw import (
    DRAW_ALGORITHM,
    validate_contest_for_draw,
    get_eligible_participation_ids,
    get_contest_prizes,
    perform_contest_draw,
)

from notifications.models import Notification

from .factories import (
    create_user,
    create_admin,
    create_staff,
    create_contest,
    create_open_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_prize,
    create_participation,
    create_eligible_participation,
    create_ineligible_participation,
    create_draw,
)


# =========================================================
# DRAW VALIDATION TESTS
# =========================================================

class DrawValidationTests(TestCase):

    def assert_validation_error(
        self,
        contest,
        expected_code,
    ):

        with self.assertRaises(ValidationError) as context:

            validate_contest_for_draw(contest)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def test_valid_closed_contest(self):

        contest = create_closed_contest()

        self.assertIsNone(
            validate_contest_for_draw(contest),
        )

    def test_draft_contest_is_rejected(self):

        self.assert_validation_error(
            create_contest(),
            "invalid_contest_status",
        )

    def test_published_contest_is_rejected(self):

        self.assert_validation_error(
            create_open_contest(),
            "invalid_contest_status",
        )

    def test_expired_published_contest_is_rejected(self):

        self.assert_validation_error(
            create_expired_contest(),
            "invalid_contest_status",
        )

    def test_completed_contest_is_rejected(self):

        self.assert_validation_error(
            create_completed_contest(),
            "invalid_contest_status",
        )

    def test_canceled_contest_is_rejected(self):

        contest = create_expired_contest(
            status=Contest.Status.CANCELED,
        )

        self.assert_validation_error(
            contest,
            "invalid_contest_status",
        )

    def test_contest_must_have_ended(self):

        contest = create_open_contest(
            status=Contest.Status.CLOSED,
        )

        self.assert_validation_error(
            contest,
            "contest_not_ended",
        )

    def test_draw_date_is_required(self):

        contest = create_closed_contest(
            draw_at=None,
        )

        self.assert_validation_error(
            contest,
            "draw_date_missing",
        )

    def test_future_draw_date_is_rejected(self):

        contest = create_closed_contest(
            draw_at=(
                timezone.now()
                + timedelta(days=1)
            ),
        )

        self.assert_validation_error(
            contest,
            "draw_not_started",
        )

    def test_draw_at_exact_scheduled_time_is_allowed(self):

        contest = create_closed_contest()

        with patch(
            "contests.services.draw.timezone.now",
            return_value=contest.draw_at,
        ):

            self.assertIsNone(
                validate_contest_for_draw(contest),
            )

    def test_existing_draw_is_rejected(self):

        contest = create_closed_contest()

        create_draw(
            contest=contest,
        )

        self.assert_validation_error(
            contest,
            "draw_already_performed",
        )


# =========================================================
# DRAW OPERATOR PERMISSION TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class DrawPermissionTests(TestCase):

    REQUIRED_PERMISSIONS = (
        "add_contestdraw",
        "add_winner",
        "change_contest",
    )

    @classmethod
    def setUpTestData(cls):

        cls.contest = create_closed_contest()

        cls.prize = create_prize(
            contest=cls.contest,
        )

        cls.participation = (
            create_eligible_participation(
                contest=cls.contest,
            )
        )

    def grant_permissions(
        self,
        user,
        codenames,
    ):

        permissions = Permission.objects.filter(
            content_type__app_label="contests",
            codename__in=codenames,
        )

        self.assertEqual(
            permissions.count(),
            len(codenames),
        )

        user.user_permissions.add(
            *permissions,
        )

    def assert_operator_rejected(
        self,
        operator,
        expected_code,
    ):

        with self.assertRaises(ValidationError) as context:

            perform_contest_draw(
                contest_id=self.contest.pk,
                performed_by=operator,
            )

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.CLOSED,
        )

        self.assertFalse(
            self.contest.draws.exists(),
        )

        self.assertFalse(
            Winner.objects.filter(
                draw__contest=self.contest,
            ).exists(),
        )

    def test_anonymous_operator_is_rejected(self):

        self.assert_operator_rejected(
            AnonymousUser(),
            "authentication_required",
        )

    def test_missing_operator_is_rejected(self):

        self.assert_operator_rejected(
            None,
            "authentication_required",
        )

    def test_inactive_admin_is_rejected(self):

        admin = create_admin(
            is_active=False,
        )

        self.assert_operator_rejected(
            admin,
            "authentication_required",
        )

    def test_regular_user_is_rejected(self):

        user = create_user()

        self.assert_operator_rejected(
            user,
            "permission_denied",
        )

    def test_admin_role_alone_is_not_sufficient(self):

        user = create_user(
            role="admin",
            is_staff=False,
            is_superuser=False,
        )

        self.assert_operator_rejected(
            user,
            "permission_denied",
        )

    def test_staff_without_permissions_is_rejected(self):

        staff = create_staff()

        self.assert_operator_rejected(
            staff,
            "permission_denied",
        )

    def test_non_staff_with_permissions_is_rejected(self):

        user = create_user(
            is_staff=False,
        )

        self.grant_permissions(
            user,
            self.REQUIRED_PERMISSIONS,
        )

        self.assert_operator_rejected(
            user,
            "permission_denied",
        )

    def test_each_required_permission_is_mandatory(self):

        for missing_permission in self.REQUIRED_PERMISSIONS:

            with self.subTest(
                missing_permission=missing_permission,
            ):

                staff = create_staff()

                permissions = [
                    permission
                    for permission in self.REQUIRED_PERMISSIONS
                    if permission != missing_permission
                ]

                self.grant_permissions(
                    staff,
                    permissions,
                )

                self.assert_operator_rejected(
                    staff,
                    "permission_denied",
                )

    def test_staff_with_all_permissions_can_draw(self):

        staff = create_staff()

        self.grant_permissions(
            staff,
            self.REQUIRED_PERMISSIONS,
        )

        draw = perform_contest_draw(
            contest_id=self.contest.pk,
            performed_by=staff,
        )

        self.assertEqual(
            draw.performed_by_id,
            staff.pk,
        )

        self.assertEqual(
            draw.winners_count,
            1,
        )

    def test_superuser_can_draw(self):

        admin = create_admin()

        draw = perform_contest_draw(
            contest_id=self.contest.pk,
            performed_by=admin,
        )

        self.assertEqual(
            draw.performed_by_id,
            admin.pk,
        )


# =========================================================
# ELIGIBLE PARTICIPANT SELECTION
# =========================================================

class EligibleParticipantTests(TestCase):

    def setUp(self):

        self.contest = create_closed_contest()

    def test_eligible_participant_is_included(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        result = get_eligible_participation_ids(
            self.contest,
        )

        self.assertEqual(
            result,
            [participation.pk],
        )

    def test_ineligible_participant_is_excluded(self):

        create_ineligible_participation(
            contest=self.contest,
        )

        self.assertEqual(
            get_eligible_participation_ids(
                self.contest,
            ),
            [],
        )

    def test_inactive_user_is_excluded(self):

        user = create_user(
            is_active=False,
        )

        create_eligible_participation(
            contest=self.contest,
            user=user,
        )

        self.assertEqual(
            get_eligible_participation_ids(
                self.contest,
            ),
            [],
        )

    def test_participant_without_accepted_rules_is_excluded(self):

        create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        self.assertEqual(
            get_eligible_participation_ids(
                self.contest,
            ),
            [],
        )

    def test_participant_from_another_contest_is_excluded(self):

        another_contest = create_closed_contest()

        create_eligible_participation(
            contest=another_contest,
        )

        self.assertEqual(
            get_eligible_participation_ids(
                self.contest,
            ),
            [],
        )

    def test_eligible_participants_are_ordered_by_id(self):

        participations = [
            create_eligible_participation(
                contest=self.contest,
            )
            for _ in range(5)
        ]

        result = get_eligible_participation_ids(
            self.contest,
        )

        self.assertEqual(
            result,
            sorted(
                participation.pk
                for participation in participations
            ),
        )

    def test_mixed_participant_population(self):

        first = create_eligible_participation(
            contest=self.contest,
        )

        create_ineligible_participation(
            contest=self.contest,
        )

        create_eligible_participation(
            contest=self.contest,
            user=create_user(
                is_active=False,
            ),
        )

        second = create_eligible_participation(
            contest=self.contest,
        )

        create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        result = get_eligible_participation_ids(
            self.contest,
        )

        self.assertEqual(
            result,
            [first.pk, second.pk],
        )


# =========================================================
# PRIZE SELECTION TESTS
# =========================================================

class DrawPrizeTests(TestCase):

    def setUp(self):

        self.contest = create_closed_contest()

    def test_contest_without_prizes_is_rejected(self):

        with self.assertRaises(ValidationError) as context:

            get_contest_prizes(
                self.contest,
            )

        self.assertEqual(
            context.exception.code,
            "prizes_missing",
        )

    def test_only_current_contest_prizes_are_returned(self):

        prize = create_prize(
            contest=self.contest,
        )

        another_contest = create_closed_contest()

        create_prize(
            contest=another_contest,
        )

        result = get_contest_prizes(
            self.contest,
        )

        self.assertEqual(
            result,
            [prize],
        )

    def test_prizes_are_ordered_by_display_order(self):

        third = create_prize(
            contest=self.contest,
            display_order=3,
        )

        first = create_prize(
            contest=self.contest,
            display_order=1,
        )

        second = create_prize(
            contest=self.contest,
            display_order=2,
        )

        result = get_contest_prizes(
            self.contest,
        )

        self.assertEqual(
            result,
            [first, second, third],
        )

    def test_equal_display_order_uses_id_order(self):

        first = create_prize(
            contest=self.contest,
            display_order=1,
        )

        second = create_prize(
            contest=self.contest,
            display_order=1,
        )

        result = get_contest_prizes(
            self.contest,
        )

        self.assertEqual(
            result,
            [first, second],
        )


# =========================================================
# PERFORM CONTEST DRAW TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class PerformContestDrawTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = create_admin()

    def setUp(self):

        self.contest = create_closed_contest()

    def create_participants(
        self,
        count,
    ):

        return [
            create_eligible_participation(
                contest=self.contest,
            )
            for _ in range(count)
        ]

    def perform(self, **overrides):

        defaults = {
            "contest_id": self.contest.pk,
            "performed_by": self.admin,
        }

        defaults.update(overrides)

        return perform_contest_draw(
            **defaults,
        )

    def assert_no_draw(self):

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.CLOSED,
        )

        self.assertFalse(
            self.contest.draws.exists(),
        )

        self.assertFalse(
            Winner.objects.filter(
                draw__contest=self.contest,
            ).exists(),
        )

    # -----------------------------------------------------
    # BASIC DRAW EXECUTION
    # -----------------------------------------------------

    def test_successful_draw(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(5)

        draw = self.perform()

        self.assertIsNotNone(draw.pk)

        self.assertEqual(
            draw.contest_id,
            self.contest.pk,
        )

        self.assertEqual(
            draw.performed_by_id,
            self.admin.pk,
        )

        self.assertEqual(
            draw.eligible_participants_count,
            5,
        )

        self.assertEqual(
            draw.winners_count,
            1,
        )

        self.assertEqual(
            draw.winners.count(),
            1,
        )

    def test_successful_draw_completes_contest(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(3)

        self.perform()

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.COMPLETED,
        )

    def test_draw_does_not_finalize_results(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(3)

        self.perform()

        self.contest.refresh_from_db()

        self.assertIsNone(
            self.contest.results_finalized_at,
        )

        self.assertFalse(
            self.contest.results_are_finalized,
        )

    def test_draw_notes_are_saved(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(1)

        draw = self.perform(
            notes="Official test draw.",
        )

        self.assertEqual(
            draw.notes,
            "Official test draw.",
        )

    # -----------------------------------------------------
    # WINNER COUNTS
    # -----------------------------------------------------

    def test_more_participants_than_prizes(self):

        create_prize(
            contest=self.contest,
            quantity=2,
        )

        self.create_participants(10)

        draw = self.perform()

        self.assertEqual(
            draw.eligible_participants_count,
            10,
        )

        self.assertEqual(
            draw.winners_count,
            2,
        )

        self.assertEqual(
            draw.winners.count(),
            2,
        )

    def test_more_prizes_than_participants(self):

        create_prize(
            contest=self.contest,
            quantity=10,
        )

        self.create_participants(3)

        draw = self.perform()

        self.assertEqual(
            draw.winners_count,
            3,
        )

        self.assertEqual(
            draw.audit_data[
                "unassigned_prizes_count"
            ],
            7,
        )

    def test_equal_number_of_prizes_and_participants(self):

        create_prize(
            contest=self.contest,
            quantity=5,
        )

        participations = self.create_participants(5)

        draw = self.perform()

        self.assertEqual(
            draw.winners_count,
            5,
        )

        self.assertSetEqual(
            set(
                draw.winners.values_list(
                    "participation_id",
                    flat=True,
                )
            ),
            {
                participation.pk
                for participation in participations
            },
        )

    def test_zero_eligible_participants_is_supported(self):

        create_prize(
            contest=self.contest,
            quantity=3,
        )

        draw = self.perform()

        self.assertEqual(
            draw.eligible_participants_count,
            0,
        )

        self.assertEqual(
            draw.winners_count,
            0,
        )

        self.assertFalse(
            draw.winners.exists(),
        )

        self.assertEqual(
            draw.audit_data[
                "unassigned_prizes_count"
            ],
            3,
        )

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.COMPLETED,
        )

    def test_only_ineligible_participants_produces_no_winners(self):

        create_prize(
            contest=self.contest,
            quantity=3,
        )

        for _ in range(5):

            create_ineligible_participation(
                contest=self.contest,
            )

        draw = self.perform()

        self.assertEqual(
            draw.winners_count,
            0,
        )

        self.assertEqual(
            draw.eligible_participants_count,
            0,
        )

    # -----------------------------------------------------
    # WINNER ELIGIBILITY
    # -----------------------------------------------------

    def test_only_eligible_participants_can_win(self):

        create_prize(
            contest=self.contest,
            quantity=10,
        )

        eligible = self.create_participants(3)

        create_ineligible_participation(
            contest=self.contest,
        )

        create_eligible_participation(
            contest=self.contest,
            user=create_user(
                is_active=False,
            ),
        )

        create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        draw = self.perform()

        self.assertSetEqual(
            set(
                draw.winners.values_list(
                    "participation_id",
                    flat=True,
                )
            ),
            {
                participation.pk
                for participation in eligible
            },
        )

    def test_participant_can_win_only_once(self):

        create_prize(
            contest=self.contest,
            quantity=5,
        )

        create_prize(
            contest=self.contest,
            quantity=5,
        )

        self.create_participants(3)

        draw = self.perform()

        winner_ids = list(
            draw.winners.values_list(
                "participation_id",
                flat=True,
            )
        )

        self.assertEqual(
            len(winner_ids),
            3,
        )

        self.assertEqual(
            len(winner_ids),
            len(set(winner_ids)),
        )

    def test_winners_belong_to_current_contest(self):

        create_prize(
            contest=self.contest,
            quantity=5,
        )

        self.create_participants(3)

        another_contest = create_closed_contest()

        create_eligible_participation(
            contest=another_contest,
        )

        draw = self.perform()

        for winner in draw.winners.all():

            self.assertEqual(
                winner.participation.contest_id,
                self.contest.pk,
            )

            self.assertEqual(
                winner.prize.contest_id,
                self.contest.pk,
            )

    # -----------------------------------------------------
    # INITIAL WINNER STATE
    # -----------------------------------------------------

    def test_winners_are_initially_selected(self):

        create_prize(
            contest=self.contest,
            quantity=3,
        )

        self.create_participants(3)

        draw = self.perform()

        self.assertEqual(
            draw.winners.filter(
                status=Winner.Status.SELECTED,
            ).count(),
            3,
        )

    def test_winners_are_initially_unpublished(self):

        create_prize(
            contest=self.contest,
            quantity=3,
        )

        self.create_participants(3)

        draw = self.perform()

        for winner in draw.winners.all():

            self.assertFalse(
                winner.is_published,
            )

            self.assertIsNone(
                winner.published_at,
            )

            self.assertIsNone(
                winner.delivered_at,
            )

    def test_draw_does_not_notify_unconfirmed_winners(self):

        create_prize(
            contest=self.contest,
        )

        participations = self.create_participants(3)

        self.perform()

        self.assertFalse(
            Notification.objects.filter(
                user_id__in=[
                    participation.user_id
                    for participation in participations
                ],
                notification_type="contest_winner",
            ).exists(),
        )

    # -----------------------------------------------------
    # PRIZE ASSIGNMENT
    # -----------------------------------------------------

    def test_prize_quantities_are_respected(self):

        first_prize = create_prize(
            contest=self.contest,
            quantity=2,
            display_order=1,
        )

        second_prize = create_prize(
            contest=self.contest,
            quantity=3,
            display_order=2,
        )

        self.create_participants(10)

        draw = self.perform()

        allocations = Counter(
            draw.winners.values_list(
                "prize_id",
                flat=True,
            )
        )

        self.assertEqual(
            allocations[first_prize.pk],
            2,
        )

        self.assertEqual(
            allocations[second_prize.pk],
            3,
        )

        self.assertEqual(
            draw.winners_count,
            5,
        )

    def test_prizes_are_assigned_in_display_order(self):

        second_prize = create_prize(
            contest=self.contest,
            quantity=3,
            display_order=2,
        )

        first_prize = create_prize(
            contest=self.contest,
            quantity=2,
            display_order=1,
        )

        self.create_participants(3)

        draw = self.perform()

        self.assertEqual(
            draw.winners.filter(
                prize=first_prize,
            ).count(),
            2,
        )

        self.assertEqual(
            draw.winners.filter(
                prize=second_prize,
            ).count(),
            1,
        )

    def test_later_prize_remains_unassigned_if_no_candidates(self):

        first_prize = create_prize(
            contest=self.contest,
            quantity=3,
            display_order=1,
        )

        second_prize = create_prize(
            contest=self.contest,
            quantity=2,
            display_order=2,
        )

        self.create_participants(2)

        draw = self.perform()

        self.assertEqual(
            draw.winners.filter(
                prize=first_prize,
            ).count(),
            2,
        )

        self.assertFalse(
            draw.winners.filter(
                prize=second_prize,
            ).exists(),
        )

    # -----------------------------------------------------
    # SECURE RANDOM SELECTION
    # -----------------------------------------------------

    def test_secure_random_generator_is_used(self):

        create_prize(
            contest=self.contest,
            quantity=2,
        )

        participations = self.create_participants(5)

        candidate_ids = [
            participation.pk
            for participation in participations
        ]

        selected_ids = [
            participations[3].pk,
            participations[1].pk,
        ]

        with patch(
            "contests.services.draw.secrets.SystemRandom",
        ) as mocked_generator:

            mocked_generator.return_value.sample.return_value = (
                selected_ids
            )

            draw = self.perform()

        mocked_generator.assert_called_once_with()

        mocked_generator.return_value.sample.assert_called_once_with(
            candidate_ids,
            k=2,
        )

        self.assertSetEqual(
            set(
                draw.winners.values_list(
                    "participation_id",
                    flat=True,
                )
            ),
            set(selected_ids),
        )

        self.assertEqual(
            draw.audit_data[
                "selected_participation_ids"
            ],
            selected_ids,
        )

    def test_random_selection_order_controls_prize_assignment(self):

        first_prize = create_prize(
            contest=self.contest,
            quantity=1,
            display_order=1,
        )

        second_prize = create_prize(
            contest=self.contest,
            quantity=1,
            display_order=2,
        )

        participations = self.create_participants(3)

        selected_ids = [
            participations[2].pk,
            participations[0].pk,
        ]

        with patch(
            "contests.services.draw.secrets.SystemRandom",
        ) as mocked_generator:

            mocked_generator.return_value.sample.return_value = (
                selected_ids
            )

            draw = self.perform()

        first_winner = draw.winners.get(
            prize=first_prize,
        )

        second_winner = draw.winners.get(
            prize=second_prize,
        )

        self.assertEqual(
            first_winner.participation_id,
            selected_ids[0],
        )

        self.assertEqual(
            second_winner.participation_id,
            selected_ids[1],
        )

    # -----------------------------------------------------
    # INVALID DRAW EXECUTION
    # -----------------------------------------------------

    def test_unknown_contest_is_rejected(self):

        with self.assertRaises(ValidationError) as context:

            self.perform(
                contest_id=-1,
            )

        self.assertEqual(
            context.exception.code,
            "contest_not_found",
        )

        self.assert_no_draw()

    def test_draw_without_prizes_is_rejected(self):

        self.create_participants(3)

        with self.assertRaises(ValidationError) as context:

            self.perform()

        self.assertEqual(
            context.exception.code,
            "prizes_missing",
        )

        self.assert_no_draw()

    def test_second_draw_is_rejected(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(3)

        first_draw = self.perform()

        with self.assertRaises(ValidationError) as context:

            self.perform()

        self.assertEqual(
            context.exception.code,
            "invalid_contest_status",
        )

        self.assertEqual(
            self.contest.draws.count(),
            1,
        )

        self.assertEqual(
            self.contest.draws.get().pk,
            first_draw.pk,
        )

        self.assertEqual(
            first_draw.winners.count(),
            1,
        )

    def test_existing_draw_is_rejected_even_if_contest_is_closed(self):

        create_prize(
            contest=self.contest,
        )

        original_draw = create_draw(
            contest=self.contest,
        )

        with self.assertRaises(ValidationError) as context:

            self.perform()

        self.assertEqual(
            context.exception.code,
            "draw_already_performed",
        )

        self.assertEqual(
            self.contest.draws.count(),
            1,
        )

        self.assertEqual(
            self.contest.draws.get().pk,
            original_draw.pk,
        )

    # -----------------------------------------------------
    # TRANSACTION ROLLBACK
    # -----------------------------------------------------

    def test_random_selection_failure_does_not_create_draw(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(3)

        with patch(
            "contests.services.draw.secrets.SystemRandom",
        ) as mocked_generator:

            mocked_generator.return_value.sample.side_effect = (
                RuntimeError(
                    "Simulated random selection failure",
                )
            )

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_draw()

    def test_winner_creation_failure_rolls_back_draw(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(3)

        with patch(
            "contests.services.draw."
            "Winner.objects.bulk_create",
            side_effect=RuntimeError(
                "Simulated winner creation failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_draw()

    def test_contest_update_failure_rolls_back_draw_and_winners(self):

        create_prize(
            contest=self.contest,
        )

        self.create_participants(3)

        with patch(
            "contests.services.draw.Contest.save",
            side_effect=RuntimeError(
                "Simulated contest update failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_draw()

    def test_draw_can_be_retried_after_rollback(self):

        create_prize(
            contest=self.contest,
            quantity=2,
        )

        self.create_participants(3)

        with patch(
            "contests.services.draw."
            "Winner.objects.bulk_create",
            side_effect=RuntimeError(
                "Temporary failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_draw()

        draw = self.perform()

        self.assertEqual(
            draw.winners_count,
            2,
        )

        self.assertEqual(
            self.contest.draws.count(),
            1,
        )

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.COMPLETED,
        )


# =========================================================
# DRAW AUDIT DATA TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class DrawAuditTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = create_admin()

        cls.contest = create_closed_contest()

        cls.first_prize = create_prize(
            contest=cls.contest,
            quantity=2,
            display_order=1,
        )

        cls.second_prize = create_prize(
            contest=cls.contest,
            quantity=3,
            display_order=2,
        )

        cls.participations = [
            create_eligible_participation(
                contest=cls.contest,
            )
            for _ in range(4)
        ]

        cls.ineligible_participation = (
            create_ineligible_participation(
                contest=cls.contest,
            )
        )

        cls.inactive_participation = (
            create_eligible_participation(
                contest=cls.contest,
                user=create_user(
                    is_active=False,
                ),
            )
        )

        cls.draw = perform_contest_draw(
            contest_id=cls.contest.pk,
            performed_by=cls.admin,
            notes="Audited draw.",
        )

        cls.draw.refresh_from_db()

    def test_audit_version_and_algorithm(self):

        audit = self.draw.audit_data

        self.assertEqual(
            audit["version"],
            1,
        )

        self.assertEqual(
            audit["algorithm"],
            DRAW_ALGORITHM,
        )

        self.assertEqual(
            audit["algorithm"],
            "system_random_sample_v1",
        )

    def test_audit_identifies_contest(self):

        audit = self.draw.audit_data

        self.assertEqual(
            audit["contest_id"],
            self.contest.pk,
        )

        self.assertEqual(
            audit["contest_slug"],
            self.contest.slug,
        )

    def test_audit_identifies_operator(self):

        self.assertEqual(
            self.draw.audit_data[
                "performed_by_id"
            ],
            self.admin.pk,
        )

    def test_audit_contains_execution_and_scheduled_dates(self):

        from datetime import datetime

        audit = self.draw.audit_data

        executed_at = datetime.fromisoformat(
            audit["draw_executed_at"],
        )

        scheduled_at = datetime.fromisoformat(
            audit["scheduled_draw_at"],
        )

        self.assertEqual(
            scheduled_at,
            self.contest.draw_at,
        )

        self.assertGreaterEqual(
            executed_at,
            scheduled_at,
        )

        self.assertLessEqual(
            executed_at,
            self.draw.performed_at,
        )

    def test_audit_contains_complete_eligible_candidate_list(self):

        audit = self.draw.audit_data

        expected_ids = sorted(
            participation.pk
            for participation in self.participations
        )

        self.assertEqual(
            audit["eligible_participation_ids"],
            expected_ids,
        )

        self.assertEqual(
            audit["eligible_participants_count"],
            4,
        )

    def test_audit_excludes_ineligible_participants(self):

        self.assertNotIn(
            self.ineligible_participation.pk,
            self.draw.audit_data[
                "eligible_participation_ids"
            ],
        )

    def test_audit_excludes_inactive_users(self):

        self.assertNotIn(
            self.inactive_participation.pk,
            self.draw.audit_data[
                "eligible_participation_ids"
            ],
        )

    def test_audit_contains_correct_prize_and_winner_counts(self):

        audit = self.draw.audit_data

        self.assertEqual(
            audit["total_available_prizes"],
            5,
        )

        self.assertEqual(
            audit["winners_count"],
            4,
        )

        self.assertEqual(
            audit["unassigned_prizes_count"],
            1,
        )

    def test_audit_contains_prize_snapshot(self):

        self.assertEqual(
            self.draw.audit_data["prizes"],
            [
                {
                    "prize_id": self.first_prize.pk,
                    "name": self.first_prize.name,
                    "quantity": 2,
                    "display_order": 1,
                },
                {
                    "prize_id": self.second_prize.pk,
                    "name": self.second_prize.name,
                    "quantity": 3,
                    "display_order": 2,
                },
            ],
        )

    def test_audit_selected_participants_match_winners(self):

        selected_ids = self.draw.audit_data[
            "selected_participation_ids"
        ]

        actual_ids = set(
            self.draw.winners.values_list(
                "participation_id",
                flat=True,
            )
        )

        self.assertSetEqual(
            set(selected_ids),
            actual_ids,
        )

        self.assertEqual(
            len(selected_ids),
            len(actual_ids),
        )

    def test_audit_assignments_match_persisted_winners(self):

        assignments = self.draw.audit_data[
            "assignments"
        ]

        expected = {
            (
                assignment["participation_id"],
                assignment["prize_id"],
            )
            for assignment in assignments
        }

        actual = set(
            self.draw.winners.values_list(
                "participation_id",
                "prize_id",
            )
        )

        self.assertSetEqual(
            expected,
            actual,
        )

        self.assertEqual(
            len(assignments),
            self.draw.winners_count,
        )

    def test_audit_contains_eligibility_policy(self):

        self.assertEqual(
            self.draw.audit_data[
                "eligibility_policy"
            ],
            {
                "is_eligible": True,
                "accepted_rules": True,
                "user_is_active": True,
            },
        )

    def test_audit_contains_selection_policy(self):

        self.assertEqual(
            self.draw.audit_data[
                "selection_policy"
            ],
            "One prize per eligible participant.",
        )

    def test_audit_contains_prize_assignment_policy(self):

        self.assertEqual(
            self.draw.audit_data[
                "prize_assignment_policy"
            ],
            "Prizes assigned in display order.",
        )

    def test_audit_prize_snapshot_survives_prize_name_change(self):

        original_name = self.first_prize.name

        self.first_prize.name = "Updated prize name"

        self.first_prize.save(
            update_fields=["name"],
        )

        self.draw.refresh_from_db()

        self.assertEqual(
            self.draw.audit_data["prizes"][0]["name"],
            original_name,
        )