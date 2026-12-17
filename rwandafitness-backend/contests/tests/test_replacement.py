from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import (
    AnonymousUser,
    Permission,
)
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from contests.models import Contest, Winner

from contests.services.replacement import (
    REPLACEMENT_ALGORITHM,
    validate_replacement_operator,
    validate_contest_for_replacement,
    get_replacement_history,
    validate_prize_capacity,
    get_replacement_candidate_ids,
    perform_replacement_draw,
)

from notifications.models import Notification

from .factories import (
    create_user,
    create_admin,
    create_staff,
    create_closed_contest,
    create_completed_contest,
    create_finalized_contest,
    create_prize,
    create_draw,
    create_winner,
    create_published_winner,
    create_delivered_winner,
    create_disqualified_winner,
    create_eligible_participation,
    create_ineligible_participation,
    create_participation,
)


# =========================================================
# OPERATOR PERMISSION TESTS
# =========================================================

class ReplacementPermissionTests(TestCase):

    REQUIRED_PERMISSIONS = (
        "change_contest",
        "change_contestdraw",
        "change_winner",
        "add_winner",
    )

    def grant_permissions(self, user, codenames):

        permissions = Permission.objects.filter(
            content_type__app_label="contests",
            codename__in=codenames,
        )

        self.assertEqual(
            permissions.count(),
            len(codenames),
        )

        user.user_permissions.add(*permissions)

    def assert_operator_error(self, operator, code):

        with self.assertRaises(ValidationError) as context:

            validate_replacement_operator(operator)

        self.assertEqual(
            context.exception.code,
            code,
        )

    def test_anonymous_operator_is_rejected(self):

        self.assert_operator_error(
            AnonymousUser(),
            "authentication_required",
        )

    def test_missing_operator_is_rejected(self):

        self.assert_operator_error(
            None,
            "authentication_required",
        )

    def test_inactive_admin_is_rejected(self):

        self.assert_operator_error(
            create_admin(is_active=False),
            "authentication_required",
        )

    def test_regular_user_is_rejected(self):

        self.assert_operator_error(
            create_user(),
            "permission_denied",
        )

    def test_staff_without_permissions_is_rejected(self):

        self.assert_operator_error(
            create_staff(),
            "permission_denied",
        )

    def test_admin_role_alone_is_not_sufficient(self):

        self.assert_operator_error(
            create_user(role="admin"),
            "permission_denied",
        )

    def test_non_staff_with_permissions_is_rejected(self):

        user = create_user(is_staff=False)

        self.grant_permissions(
            user,
            self.REQUIRED_PERMISSIONS,
        )

        self.assert_operator_error(
            user,
            "permission_denied",
        )

    def test_each_required_permission_is_mandatory(self):

        for missing in self.REQUIRED_PERMISSIONS:

            with self.subTest(missing=missing):

                staff = create_staff()

                self.grant_permissions(
                    staff,
                    [
                        permission
                        for permission in self.REQUIRED_PERMISSIONS
                        if permission != missing
                    ],
                )

                self.assert_operator_error(
                    staff,
                    "permission_denied",
                )

    def test_staff_with_all_permissions_is_authorized(self):

        staff = create_staff()

        self.grant_permissions(
            staff,
            self.REQUIRED_PERMISSIONS,
        )

        self.assertIsNone(
            validate_replacement_operator(staff),
        )

    def test_superuser_is_authorized(self):

        self.assertIsNone(
            validate_replacement_operator(
                create_admin(),
            ),
        )


# =========================================================
# CONTEST VALIDATION TESTS
# =========================================================

class ReplacementContestValidationTests(TestCase):

    def assert_contest_error(self, contest, code):

        with self.assertRaises(ValidationError) as context:

            validate_contest_for_replacement(contest)

        self.assertEqual(
            context.exception.code,
            code,
        )

    def test_completed_contest_is_valid(self):

        contest = create_completed_contest()

        self.assertIsNone(
            validate_contest_for_replacement(contest),
        )

    def test_non_completed_contests_are_rejected(self):

        for status in (
            Contest.Status.DRAFT,
            Contest.Status.PUBLISHED,
            Contest.Status.CLOSED,
            Contest.Status.CANCELED,
        ):

            with self.subTest(status=status):

                contest = create_completed_contest(
                    status=status,
                )

                self.assert_contest_error(
                    contest,
                    "contest_not_completed",
                )

    def test_contest_must_have_ended(self):

        now = timezone.now()

        contest = create_completed_contest(
            starts_at=now - timedelta(days=1),
            ends_at=now + timedelta(days=1),
        )

        self.assert_contest_error(
            contest,
            "contest_not_ended",
        )

    def test_finalized_contest_is_rejected(self):

        self.assert_contest_error(
            create_finalized_contest(),
            "results_already_finalized",
        )


# =========================================================
# REPLACEMENT HISTORY TESTS
# =========================================================

class ReplacementHistoryTests(TestCase):

    def setUp(self):

        self.contest = create_completed_contest()

    def create_draw_with_audit(self, audit_data):

        return create_draw(
            contest=self.contest,
            audit_data=audit_data,
        )

    def test_missing_history_returns_empty_list(self):

        draw = self.create_draw_with_audit(
            {"version": 1},
        )

        self.assertEqual(
            get_replacement_history(draw),
            [],
        )

    def test_existing_history_is_returned(self):

        history = [
            {
                "replaced_winner_id": 10,
                "replacement_winner_id": 20,
            },
        ]

        draw = self.create_draw_with_audit(
            {"replacements": history},
        )

        self.assertEqual(
            get_replacement_history(draw),
            history,
        )

    def test_history_returns_separate_list(self):

        draw = self.create_draw_with_audit(
            {
                "replacements": [
                    {"replaced_winner_id": 10},
                ],
            },
        )

        history = get_replacement_history(draw)

        history.append(
            {"replaced_winner_id": 20},
        )

        self.assertEqual(
            len(draw.audit_data["replacements"]),
            1,
        )

    def test_invalid_audit_data_is_rejected(self):

        for audit_data in (
            [],
            "invalid",
            123,
        ):

            with self.subTest(audit_data=audit_data):

                draw = self.create_draw_with_audit(
                    audit_data,
                )

                with self.assertRaises(
                    ValidationError,
                ) as context:

                    get_replacement_history(draw)

                self.assertEqual(
                    context.exception.code,
                    "invalid_draw_audit_data",
                )

    def test_invalid_replacement_history_is_rejected(self):

        for history in (
            {},
            "invalid",
            [123],
            [{}],
            [{"replacement_winner_id": 20}],
        ):

            with self.subTest(history=history):

                draw = self.create_draw_with_audit(
                    {"replacements": history},
                )

                with self.assertRaises(
                    ValidationError,
                ) as context:

                    get_replacement_history(draw)

                self.assertEqual(
                    context.exception.code,
                    "invalid_replacement_history",
                )

    def test_finalization_audit_prevents_replacement(self):

        draw = self.create_draw_with_audit(
            {
                "results_finalization": {
                    "version": 1,
                },
            },
        )

        with self.assertRaises(ValidationError) as context:

            get_replacement_history(draw)

        self.assertEqual(
            context.exception.code,
            "results_already_finalized",
        )


# =========================================================
# REPLACEMENT CANDIDATE TESTS
# =========================================================

class ReplacementCandidateTests(TestCase):

    def setUp(self):

        self.contest = create_completed_contest()

        self.draw = create_draw(
            contest=self.contest,
        )

        self.prize = create_prize(
            contest=self.contest,
            quantity=10,
        )

    def get_candidates(self):

        return get_replacement_candidate_ids(
            contest=self.contest,
        )

    def test_eligible_participant_is_included(self):

        participation = create_eligible_participation(
            contest=self.contest,
        )

        self.assertEqual(
            self.get_candidates(),
            [participation.pk],
        )

    def test_ineligible_participant_is_excluded(self):

        create_ineligible_participation(
            contest=self.contest,
        )

        self.assertEqual(
            self.get_candidates(),
            [],
        )

    def test_inactive_user_is_excluded(self):

        create_eligible_participation(
            contest=self.contest,
            user=create_user(is_active=False),
        )

        self.assertEqual(
            self.get_candidates(),
            [],
        )

    def test_participant_without_accepted_rules_is_excluded(self):

        create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        self.assertEqual(
            self.get_candidates(),
            [],
        )

    def test_other_contest_participant_is_excluded(self):

        create_eligible_participation(
            contest=create_completed_contest(),
        )

        self.assertEqual(
            self.get_candidates(),
            [],
        )

    def test_all_previous_winner_statuses_are_excluded(self):

        for status in Winner.Status.values:

            with self.subTest(status=status):

                participation = (
                    create_eligible_participation(
                        contest=self.contest,
                    )
                )

                create_winner(
                    draw=self.draw,
                    participation=participation,
                    prize=self.prize,
                    status=status,
                )

                self.assertNotIn(
                    participation.pk,
                    self.get_candidates(),
                )

    def test_previous_winner_from_another_contest_is_allowed(self):

        user = create_user()

        other_contest = create_completed_contest()

        other_draw = create_draw(
            contest=other_contest,
        )

        other_participation = (
            create_eligible_participation(
                contest=other_contest,
                user=user,
            )
        )

        create_winner(
            draw=other_draw,
            participation=other_participation,
        )

        current_participation = (
            create_eligible_participation(
                contest=self.contest,
                user=user,
            )
        )

        self.assertEqual(
            self.get_candidates(),
            [current_participation.pk],
        )

    def test_reactivated_user_can_become_candidate(self):

        user = create_user(is_active=False)

        participation = create_eligible_participation(
            contest=self.contest,
            user=user,
        )

        self.assertEqual(
            self.get_candidates(),
            [],
        )

        user.is_active = True

        user.save(
            update_fields=["is_active"],
        )

        self.assertEqual(
            self.get_candidates(),
            [participation.pk],
        )

    def test_candidates_are_ordered_by_id(self):

        participations = [
            create_eligible_participation(
                contest=self.contest,
            )
            for _ in range(5)
        ]

        self.assertEqual(
            self.get_candidates(),
            sorted(
                participation.pk
                for participation in participations
            ),
        )


# =========================================================
# PRIZE CAPACITY TESTS
# =========================================================

class ReplacementPrizeCapacityTests(TestCase):

    def setUp(self):

        self.contest = create_completed_contest()

        self.draw = create_draw(
            contest=self.contest,
        )

        self.prize = create_prize(
            contest=self.contest,
            quantity=1,
        )

    def validate(self):

        return validate_prize_capacity(
            contest=self.contest,
            prize=self.prize,
        )

    def test_unassigned_prize_has_capacity(self):

        self.assertIsNone(
            self.validate(),
        )

    def test_disqualified_winner_releases_capacity(self):

        create_disqualified_winner(
            draw=self.draw,
            prize=self.prize,
        )

        self.assertIsNone(
            self.validate(),
        )

    def test_active_winner_consumes_capacity(self):

        create_winner(
            draw=self.draw,
            prize=self.prize,
        )

        with self.assertRaises(ValidationError) as context:

            self.validate()

        self.assertEqual(
            context.exception.code,
            "prize_capacity_reached",
        )

    def test_delivered_winner_consumes_capacity(self):

        create_delivered_winner(
            draw=self.draw,
            prize=self.prize,
        )

        with self.assertRaises(ValidationError) as context:

            self.validate()

        self.assertEqual(
            context.exception.code,
            "prize_capacity_reached",
        )

    def test_multiple_prize_units_are_supported(self):

        self.prize.quantity = 2

        self.prize.save(
            update_fields=["quantity"],
        )

        create_winner(
            draw=self.draw,
            prize=self.prize,
        )

        self.assertIsNone(
            self.validate(),
        )

    def test_invalid_prize_quantity_is_rejected(self):

        # Test defensive validation without bypassing
        # the database constraint.

        self.prize.quantity = 0

        with self.assertRaises(ValidationError) as context:

            self.validate()

        self.assertEqual(
            context.exception.code,
            "invalid_prize_quantity",
        )


# =========================================================
# REPLACEMENT SERVICE TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class PerformReplacementDrawTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = create_admin()

    def setUp(self):

        self.contest = create_completed_contest()

        self.draw = create_draw(
            contest=self.contest,
            audit_data={
                "version": 1,
                "algorithm": "system_random_sample_v1",
                "winners_count": 1,
            },
        )

        self.prize = create_prize(
            contest=self.contest,
            quantity=1,
        )

        self.original_winner = (
            create_disqualified_winner(
                draw=self.draw,
                prize=self.prize,
                notes="Original disqualification.",
            )
        )

        self.candidate = create_eligible_participation(
            contest=self.contest,
        )

    def perform(self, **overrides):

        defaults = {
            "winner_id": self.original_winner.pk,
            "operator": self.admin,
            "reason": "Original winner disqualified.",
        }

        defaults.update(overrides)

        return perform_replacement_draw(
            **defaults,
        )

    def assert_replacement_error(
        self,
        expected_code,
        **overrides,
    ):

        with self.assertRaises(ValidationError) as context:

            self.perform(**overrides)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def assert_no_replacement(self):

        self.draw.refresh_from_db()

        self.original_winner.refresh_from_db()

        self.contest.refresh_from_db()

        self.assertEqual(
            self.draw.winners.count(),
            1,
        )

        self.assertEqual(
            self.original_winner.status,
            Winner.Status.DISQUALIFIED,
        )

        self.assertEqual(
            self.original_winner.notes,
            "Original disqualification.",
        )

        self.assertNotIn(
            "replacements",
            self.draw.audit_data,
        )

        self.assertEqual(
            self.contest.status,
            Contest.Status.COMPLETED,
        )

    # -----------------------------------------------------
    # SUCCESSFUL REPLACEMENT
    # -----------------------------------------------------

    def test_successful_replacement(self):

        winner = self.perform()

        self.assertIsNotNone(winner.pk)

        self.assertNotEqual(
            winner.pk,
            self.original_winner.pk,
        )

        self.assertEqual(
            winner.participation_id,
            self.candidate.pk,
        )

        self.assertEqual(
            winner.prize_id,
            self.prize.pk,
        )

        self.assertEqual(
            winner.draw_id,
            self.draw.pk,
        )

    def test_replacement_winner_is_initially_selected(self):

        winner = self.perform()

        self.assertEqual(
            winner.status,
            Winner.Status.SELECTED,
        )

    def test_replacement_winner_is_initially_unpublished(self):

        winner = self.perform()

        self.assertFalse(winner.is_published)

        self.assertIsNone(winner.published_at)

        self.assertIsNone(winner.delivered_at)

    def test_original_winner_remains_disqualified(self):

        self.perform()

        self.original_winner.refresh_from_db()

        self.assertEqual(
            self.original_winner.status,
            Winner.Status.DISQUALIFIED,
        )

        self.assertFalse(
            self.original_winner.is_published,
        )

    def test_replacement_preserves_original_draw(self):

        self.perform()

        self.assertEqual(
            self.contest.draws.count(),
            1,
        )

        self.assertEqual(
            self.contest.draws.get().pk,
            self.draw.pk,
        )

    def test_replacement_preserves_initial_draw_counters(self):

        original_eligible_count = (
            self.draw.eligible_participants_count
        )

        original_winners_count = (
            self.draw.winners_count
        )

        self.perform()

        self.draw.refresh_from_db()

        self.assertEqual(
            self.draw.eligible_participants_count,
            original_eligible_count,
        )

        self.assertEqual(
            self.draw.winners_count,
            original_winners_count,
        )

    def test_replacement_preserves_contest_status(self):

        self.perform()

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.COMPLETED,
        )

        self.assertIsNone(
            self.contest.results_finalized_at,
        )

    def test_replacement_does_not_notify_unconfirmed_winner(self):

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            winner = self.perform()

        self.assertFalse(
            Notification.objects.filter(
                user=winner.participation.user,
                notification_type="contest_winner",
            ).exists(),
        )

    def test_replacement_respects_prize_capacity(self):

        self.perform()

        active_winners = (
            Winner.objects.filter(
                draw__contest=self.contest,
                prize=self.prize,
            )
            .exclude(
                status=Winner.Status.DISQUALIFIED,
            )
        )

        self.assertEqual(
            active_winners.count(),
            1,
        )

    # -----------------------------------------------------
    # INVALID REPLACEMENT REQUESTS
    # -----------------------------------------------------

    def test_missing_winner_is_rejected(self):

        self.assert_replacement_error(
            "winner_not_found",
            winner_id=-1,
        )

        self.assert_no_replacement()

    def test_unauthorized_operator_is_rejected(self):

        self.assert_replacement_error(
            "permission_denied",
            operator=create_user(),
        )

        self.assert_no_replacement()

    def test_empty_reason_is_rejected(self):

        for reason in ("", " ", "\n\t", None):

            with self.subTest(reason=reason):

                self.assert_replacement_error(
                    "replacement_reason_required",
                    reason=reason,
                )

        self.assert_no_replacement()

    def test_reason_above_maximum_length_is_rejected(self):

        self.assert_replacement_error(
            "replacement_reason_too_long",
            reason="a" * 2001,
        )

        self.assert_no_replacement()

    def test_maximum_reason_length_is_accepted(self):

        reason = "a" * 2000

        self.perform(reason=reason)

        self.draw.refresh_from_db()

        self.assertEqual(
            self.draw.audit_data["replacements"][0]["reason"],
            reason,
        )

    def test_reason_is_trimmed(self):

        self.perform(
            reason="  Winner unavailable.  ",
        )

        self.draw.refresh_from_db()

        self.assertEqual(
            self.draw.audit_data["replacements"][0]["reason"],
            "Winner unavailable.",
        )

    def test_non_disqualified_winner_cannot_be_replaced(self):

        for status in (
            Winner.Status.SELECTED,
            Winner.Status.CONTACTED,
            Winner.Status.CONFIRMED,
            Winner.Status.DELIVERED,
        ):

            with self.subTest(status=status):

                winner = create_winner(
                    draw=self.draw,
                    prize=self.prize,
                    status=status,
                )

                self.assert_replacement_error(
                    "winner_not_disqualified",
                    winner_id=winner.pk,
                )

    def test_published_disqualified_winner_is_rejected(self):

        self.original_winner.is_published = True

        self.original_winner.published_at = timezone.now()

        self.original_winner.save(
            update_fields=[
                "is_published",
                "published_at",
            ],
        )

        self.assert_replacement_error(
            "winner_still_published",
        )

        self.assertEqual(
            self.draw.winners.count(),
            1,
        )

    def test_remaining_publication_timestamp_is_rejected(self):

        self.original_winner.published_at = timezone.now()

        self.original_winner.save(
            update_fields=["published_at"],
        )

        self.assert_replacement_error(
            "winner_still_published",
        )

    def test_delivered_prize_cannot_be_reassigned(self):

        self.original_winner.delivered_at = timezone.now()

        self.original_winner.save(
            update_fields=["delivered_at"],
        )

        self.assert_replacement_error(
            "prize_already_delivered",
        )

    def test_finalized_results_prevent_replacement(self):

        self.contest.results_finalized_at = timezone.now()

        self.contest.results_finalized_by = self.admin

        self.contest.save(
            update_fields=[
                "results_finalized_at",
                "results_finalized_by",
            ],
        )

        self.assert_replacement_error(
            "results_already_finalized",
        )

        self.assert_no_replacement()

    def test_finalization_audit_prevents_replacement(self):

        self.draw.audit_data["results_finalization"] = {
            "version": 1,
        }

        self.draw.save(
            update_fields=["audit_data"],
        )

        self.assert_replacement_error(
            "results_already_finalized",
        )

        self.assert_no_replacement()

    def test_non_completed_contest_prevents_replacement(self):

        self.contest.status = Contest.Status.CLOSED

        self.contest.save(
            update_fields=["status"],
        )

        self.assert_replacement_error(
            "contest_not_completed",
        )

        self.assertEqual(
            self.draw.winners.count(),
            1,
        )

    def test_replacement_without_candidates_is_rejected(self):

        self.candidate.is_eligible = False

        self.candidate.save(
            update_fields=["is_eligible"],
        )

        self.assert_replacement_error(
            "no_replacement_candidates",
        )

        self.assert_no_replacement()

    def test_inactive_candidate_cannot_be_selected(self):

        self.candidate.user.is_active = False

        self.candidate.user.save(
            update_fields=["is_active"],
        )

        self.assert_replacement_error(
            "no_replacement_candidates",
        )

        self.assert_no_replacement()

    def test_full_prize_capacity_prevents_replacement(self):

        create_winner(
            draw=self.draw,
            prize=self.prize,
        )

        self.assert_replacement_error(
            "prize_capacity_reached",
        )

        self.assertEqual(
            self.draw.winners.count(),
            2,
        )

    def test_foreign_participation_is_rejected(self):

        other_contest = create_completed_contest()

        other_participation = (
            create_eligible_participation(
                contest=other_contest,
            )
        )

        self.original_winner.participation = (
            other_participation
        )

        self.original_winner.save(
            update_fields=["participation"],
        )

        self.assert_replacement_error(
            "invalid_winner_participation",
        )

    def test_foreign_prize_is_rejected(self):

        other_contest = create_completed_contest()

        other_prize = create_prize(
            contest=other_contest,
        )

        self.original_winner.prize = other_prize

        self.original_winner.save(
            update_fields=["prize"],
        )

        self.assert_replacement_error(
            "prize_not_found",
        )

    # -----------------------------------------------------
    # DUPLICATE AND SUCCESSIVE REPLACEMENTS
    # -----------------------------------------------------

    def test_original_winner_cannot_be_replaced_twice(self):

        first_replacement = self.perform()

        create_eligible_participation(
            contest=self.contest,
        )

        self.assert_replacement_error(
            "winner_already_replaced",
        )

        self.draw.refresh_from_db()

        self.assertEqual(
            self.draw.winners.count(),
            2,
        )

        self.assertEqual(
            len(
                self.draw.audit_data["replacements"]
            ),
            1,
        )

        self.assertTrue(
            self.draw.winners.filter(
                pk=first_replacement.pk,
            ).exists(),
        )

    def test_disqualified_replacement_can_be_replaced(self):

        first_replacement = self.perform()

        first_replacement.status = (
            Winner.Status.DISQUALIFIED
        )

        first_replacement.save(
            update_fields=["status"],
        )

        second_candidate = (
            create_eligible_participation(
                contest=self.contest,
            )
        )

        second_replacement = self.perform(
            winner_id=first_replacement.pk,
            reason="First replacement unavailable.",
        )

        self.assertEqual(
            second_replacement.participation_id,
            second_candidate.pk,
        )

        self.assertEqual(
            second_replacement.prize_id,
            self.prize.pk,
        )

        self.assertEqual(
            second_replacement.draw_id,
            self.draw.pk,
        )

        self.draw.refresh_from_db()

        self.assertEqual(
            len(
                self.draw.audit_data["replacements"]
            ),
            2,
        )

    def test_previous_replacement_cannot_win_again(self):

        first_replacement = self.perform()

        first_replacement.status = (
            Winner.Status.DISQUALIFIED
        )

        first_replacement.save(
            update_fields=["status"],
        )

        self.assert_replacement_error(
            "no_replacement_candidates",
            winner_id=first_replacement.pk,
        )

        self.assertEqual(
            self.draw.winners.count(),
            2,
        )

    # -----------------------------------------------------
    # SECURE RANDOM SELECTION
    # -----------------------------------------------------

    def test_secure_random_generator_is_used(self):

        second_candidate = (
            create_eligible_participation(
                contest=self.contest,
            )
        )

        candidate_ids = [
            self.candidate.pk,
            second_candidate.pk,
        ]

        with patch(
            "contests.services.replacement."
            "secrets.SystemRandom",
        ) as mocked_generator:

            mocked_generator.return_value.choice.return_value = (
                second_candidate.pk
            )

            winner = self.perform()

        mocked_generator.assert_called_once_with()

        mocked_generator.return_value.choice.assert_called_once_with(
            candidate_ids,
        )

        self.assertEqual(
            winner.participation_id,
            second_candidate.pk,
        )

    # -----------------------------------------------------
    # TRANSACTION ROLLBACK
    # -----------------------------------------------------

    def test_random_selection_failure_rolls_back(self):

        with patch(
            "contests.services.replacement."
            "secrets.SystemRandom",
        ) as mocked_generator:

            mocked_generator.return_value.choice.side_effect = (
                RuntimeError("Random selection failure")
            )

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_replacement()

    def test_winner_creation_failure_rolls_back(self):

        with patch(
            "contests.services.replacement.Winner.save",
            side_effect=RuntimeError(
                "Winner creation failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_replacement()

    def test_audit_failure_rolls_back_new_winner_and_notes(self):

        with patch(
            "contests.services.replacement."
            "record_replacement_audit",
            side_effect=RuntimeError(
                "Audit storage failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_replacement()

    def test_draw_save_failure_rolls_back_replacement(self):

        with patch(
            "contests.services.replacement.ContestDraw.save",
            side_effect=RuntimeError(
                "Draw storage failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_replacement()

    def test_replacement_can_be_retried_after_rollback(self):

        with patch(
            "contests.services.replacement."
            "record_replacement_audit",
            side_effect=RuntimeError(
                "Temporary audit failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.perform()

        self.assert_no_replacement()

        winner = self.perform()

        self.assertIsNotNone(winner.pk)

        self.assertEqual(
            self.draw.winners.count(),
            2,
        )


# =========================================================
# REPLACEMENT AUDIT TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ReplacementAuditTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = create_admin()

        cls.contest = create_completed_contest()

        cls.prize = create_prize(
            contest=cls.contest,
        )

        cls.draw = create_draw(
            contest=cls.contest,
            audit_data={
                "version": 1,
                "algorithm": "system_random_sample_v1",
                "initial_audit_marker": "Preserve this.",
            },
        )

        cls.original_winner = (
            create_disqualified_winner(
                draw=cls.draw,
                prize=cls.prize,
                notes="Original disqualification.",
            )
        )

        cls.candidates = [
            create_eligible_participation(
                contest=cls.contest,
            )
            for _ in range(3)
        ]

        cls.reason = "Original winner unavailable."

        cls.replacement = perform_replacement_draw(
            winner_id=cls.original_winner.pk,
            operator=cls.admin,
            reason=cls.reason,
        )

        cls.draw.refresh_from_db()

        cls.original_winner.refresh_from_db()

    def get_audit(self):

        return self.draw.audit_data["replacements"][0]

    def test_original_audit_is_preserved(self):

        self.assertEqual(
            self.draw.audit_data["algorithm"],
            "system_random_sample_v1",
        )

        self.assertEqual(
            self.draw.audit_data["initial_audit_marker"],
            "Preserve this.",
        )

    def test_audit_version_and_algorithm(self):

        audit = self.get_audit()

        self.assertEqual(audit["version"], 1)

        self.assertEqual(
            audit["algorithm"],
            REPLACEMENT_ALGORITHM,
        )

        self.assertEqual(
            audit["algorithm"],
            "system_random_choice_v1",
        )

    def test_audit_identifies_operator(self):

        self.assertEqual(
            self.get_audit()["performed_by_id"],
            self.admin.pk,
        )

    def test_audit_contains_reason(self):

        self.assertEqual(
            self.get_audit()["reason"],
            self.reason,
        )

    def test_audit_identifies_contest_draw_and_prize(self):

        audit = self.get_audit()

        self.assertEqual(
            audit["contest_id"],
            self.contest.pk,
        )

        self.assertEqual(
            audit["draw_id"],
            self.draw.pk,
        )

        self.assertEqual(
            audit["prize_id"],
            self.prize.pk,
        )

    def test_audit_identifies_original_winner(self):

        audit = self.get_audit()

        self.assertEqual(
            audit["replaced_winner_id"],
            self.original_winner.pk,
        )

        self.assertEqual(
            audit["replaced_participation_id"],
            self.original_winner.participation_id,
        )

    def test_audit_identifies_replacement_winner(self):

        audit = self.get_audit()

        self.assertEqual(
            audit["replacement_winner_id"],
            self.replacement.pk,
        )

        self.assertEqual(
            audit["replacement_participation_id"],
            self.replacement.participation_id,
        )

    def test_audit_contains_complete_candidate_list(self):

        audit = self.get_audit()

        self.assertEqual(
            audit["eligible_candidates_count"],
            3,
        )

        self.assertEqual(
            audit["eligible_candidate_ids"],
            sorted(
                candidate.pk
                for candidate in self.candidates
            ),
        )

        self.assertIn(
            self.replacement.participation_id,
            audit["eligible_candidate_ids"],
        )

    def test_audit_excludes_original_winner(self):

        self.assertNotIn(
            self.original_winner.participation_id,
            self.get_audit()["eligible_candidate_ids"],
        )

    def test_audit_contains_execution_timestamp(self):

        from datetime import datetime

        performed_at = datetime.fromisoformat(
            self.get_audit()["performed_at"],
        )

        self.assertGreaterEqual(
            performed_at,
            self.replacement.created_at,
        )

        self.assertLessEqual(
            performed_at,
            timezone.now(),
        )

    def test_audit_contains_selection_policy(self):

        self.assertEqual(
            self.get_audit()["selection_policy"],
            (
                "Random selection among eligible participants "
                "with active accounts who have never been "
                "selected as winners in this contest."
            ),
        )

    def test_original_winner_notes_are_preserved(self):

        self.assertIn(
            "Original disqualification.",
            self.original_winner.notes,
        )

        self.assertIn(
            "Action: WINNER_REPLACED",
            self.original_winner.notes,
        )

        self.assertIn(
            f"Replacement winner ID: {self.replacement.pk}",
            self.original_winner.notes,
        )

        self.assertIn(
            self.reason,
            self.original_winner.notes,
        )

    def test_replacement_winner_contains_audit_notes(self):

        self.assertIn(
            "Action: REPLACEMENT_SELECTED",
            self.replacement.notes,
        )

        self.assertIn(
            f"Operator ID: {self.admin.pk}",
            self.replacement.notes,
        )

        self.assertIn(
            f"Replaced winner ID: {self.original_winner.pk}",
            self.replacement.notes,
        )

        self.assertIn(
            self.reason,
            self.replacement.notes,
        )