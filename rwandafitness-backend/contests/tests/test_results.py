from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import (
    AnonymousUser,
    Permission,
)
from django.core.exceptions import ValidationError
from django.test import (
    TestCase,
    TransactionTestCase,
    override_settings,
)
from django.utils import timezone

from contests.models import (
    Contest,
    ContestNotificationJob,
    Winner,
)

from contests.services.results import (
    validate_results_operator,
    validate_active_transaction,
    validate_active_winners,
    validate_prize_allocation,
    get_locked_results_contest,
    get_locked_contest_draw,
    finalize_contest_results,
    process_contest_results_notifications,
)

from notifications.models import Notification

from .factories import (
    create_user,
    create_admin,
    create_staff,
    create_completed_contest,
    create_finalized_contest,
    create_prize,
    create_draw,
    create_winner,
    create_eligible_participation,
    create_ineligible_participation,
    create_participation,
)


Status = Winner.Status
JobType = ContestNotificationJob.JobType
JobStatus = ContestNotificationJob.Status


# =========================================================
# SHARED TEST SETUP
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
)
class ResultsTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = create_admin()

        cls.contest = create_completed_contest()

        cls.draw = create_draw(
            contest=cls.contest,
            audit_data={
                "version": 1,
                "algorithm": "system_random_sample_v1",
            },
        )

        cls.prize = create_prize(
            contest=cls.contest,
            quantity=1,
        )

    def make_winner(
        self,
        status=Status.CONFIRMED,
        published=True,
        **overrides,
    ):

        defaults = {
            "draw": self.draw,
            "prize": self.prize,
            "status": status,
            "is_published": published,
            "published_at": (
                timezone.now()
                if published
                else None
            ),
            "delivered_at": (
                timezone.now()
                if status == Status.DELIVERED
                else None
            ),
        }

        defaults.update(overrides)

        return create_winner(**defaults)

    def finalize(self, **overrides):

        defaults = {
            "contest_id": self.contest.pk,
            "operator": self.admin,
        }

        defaults.update(overrides)

        return finalize_contest_results(
            **defaults,
        )

    def assert_error(
        self,
        expected_code,
        operation,
        **kwargs,
    ):

        with self.assertRaises(ValidationError) as context:

            operation(**kwargs)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def assert_not_finalized(self):

        self.contest.refresh_from_db()

        self.draw.refresh_from_db()

        self.assertIsNone(
            self.contest.results_finalized_at,
        )

        self.assertIsNone(
            self.contest.results_finalized_by_id,
        )

        self.assertNotIn(
            "results_finalization",
            self.draw.audit_data,
        )

        self.assertFalse(
            self.results_jobs().exists(),
        )

    def results_jobs(self):

        return ContestNotificationJob.objects.filter(
            contest=self.contest,
            job_type=JobType.RESULTS,
        )

    def get_audit(self):

        self.draw.refresh_from_db()

        return self.draw.audit_data[
            "results_finalization"
        ]

    def set_prize_quantity(self, quantity):

        self.prize.quantity = quantity

        self.prize.save(
            update_fields=["quantity"],
        )


# =========================================================
# OPERATOR PERMISSIONS
# =========================================================

class ResultsPermissionTests(ResultsTestCase):

    REQUIRED_PERMISSIONS = (
        "change_contest",
        "view_contestdraw",
        "view_winner",
        "view_participation",
        "view_prize",
    )

    def grant_permissions(
        self,
        user,
        excluded=None,
    ):

        codenames = [
            codename
            for codename in self.REQUIRED_PERMISSIONS
            if codename != excluded
        ]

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

    def test_missing_operator_is_rejected(self):

        self.assert_error(
            "authentication_required",
            validate_results_operator,
            operator=None,
        )

    def test_anonymous_operator_is_rejected(self):

        self.assert_error(
            "authentication_required",
            validate_results_operator,
            operator=AnonymousUser(),
        )

    def test_inactive_operator_is_rejected(self):

        self.assert_error(
            "authentication_required",
            validate_results_operator,
            operator=create_admin(
                is_active=False,
            ),
        )

    def test_regular_user_is_rejected(self):

        self.assert_error(
            "permission_denied",
            validate_results_operator,
            operator=create_user(),
        )

    def test_staff_without_permissions_is_rejected(self):

        self.assert_error(
            "permission_denied",
            validate_results_operator,
            operator=create_staff(),
        )

    def test_each_required_permission_is_mandatory(self):

        for codename in self.REQUIRED_PERMISSIONS:

            with self.subTest(
                missing_permission=codename,
            ):

                staff = create_staff()

                self.grant_permissions(
                    staff,
                    excluded=codename,
                )

                self.assert_error(
                    "permission_denied",
                    validate_results_operator,
                    operator=staff,
                )

    def test_non_staff_with_permissions_is_rejected(self):

        user = create_user(
            is_staff=False,
        )

        self.grant_permissions(user)

        self.assert_error(
            "permission_denied",
            validate_results_operator,
            operator=user,
        )

    def test_staff_with_all_permissions_is_authorized(self):

        staff = create_staff()

        self.grant_permissions(staff)

        self.assertIsNone(
            validate_results_operator(staff),
        )

    def test_superuser_is_authorized(self):

        self.assertIsNone(
            validate_results_operator(
                self.admin,
            ),
        )

    def test_unauthorized_finalization_changes_nothing(self):

        self.make_winner()

        self.assert_error(
            "permission_denied",
            self.finalize,
            operator=create_user(),
        )

        self.assert_not_finalized()

    def test_authorized_staff_can_finalize_results(self):

        self.make_winner()

        staff = create_staff()

        self.grant_permissions(staff)

        result = self.finalize(
            operator=staff,
        )

        self.assertEqual(
            result.results_finalized_by_id,
            staff.pk,
        )


# =========================================================
# TRANSACTION GUARDS
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
)
class ResultsTransactionGuardTests(
    TransactionTestCase,
):

    def test_active_transaction_is_required(self):

        with self.assertRaisesMessage(
            RuntimeError,
            "Results locking requires an active transaction.",
        ):

            validate_active_transaction()

    def test_contest_lock_requires_transaction(self):

        with self.assertRaises(RuntimeError):

            get_locked_results_contest(-1)

    def test_draw_lock_requires_transaction(self):

        with self.assertRaises(RuntimeError):

            get_locked_contest_draw(
                contest=Contest(),
            )


# =========================================================
# CONTEST AND DRAW VALIDATION
# =========================================================

class ResultsContestValidationTests(ResultsTestCase):

    def test_unknown_contest_is_rejected(self):

        self.assert_error(
            "contest_not_found",
            self.finalize,
            contest_id=-1,
        )

    def test_non_completed_contests_are_rejected(self):

        for status in (
            Contest.Status.DRAFT,
            Contest.Status.PUBLISHED,
            Contest.Status.CLOSED,
            Contest.Status.CANCELED,
        ):

            with self.subTest(status=status):

                self.contest.status = status

                self.contest.save(
                    update_fields=["status"],
                )

                self.assert_error(
                    "contest_not_completed",
                    self.finalize,
                )

        self.assert_not_finalized()

    def test_contest_must_have_ended(self):

        self.contest.ends_at = (
            timezone.now() + timedelta(days=1)
        )

        self.contest.draw_at = (
            self.contest.ends_at
            + timedelta(hours=1)
        )

        self.contest.save(
            update_fields=[
                "ends_at",
                "draw_at",
            ],
        )

        self.assert_error(
            "contest_not_ended",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_contest_without_draw_is_rejected(self):

        self.draw.delete()

        self.assert_error(
            "draw_not_found",
            self.finalize,
        )

        self.contest.refresh_from_db()

        self.assertIsNone(
            self.contest.results_finalized_at,
        )

        self.assertFalse(
            self.results_jobs().exists(),
        )

    def test_multiple_draws_are_rejected(self):

        create_draw(
            contest=self.contest,
        )

        self.assert_error(
            "multiple_contest_draws",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_existing_contest_can_be_locked(self):

        contest = get_locked_results_contest(
            self.contest.pk,
        )

        self.assertEqual(
            contest.pk,
            self.contest.pk,
        )

    def test_existing_draw_can_be_locked(self):

        draw = get_locked_contest_draw(
            contest=self.contest,
        )

        self.assertEqual(
            draw.pk,
            self.draw.pk,
        )


# =========================================================
# FINALIZATION PARAMETER VALIDATION
# =========================================================

class ResultsParameterTests(ResultsTestCase):

    def test_approval_requires_real_boolean(self):

        self.make_winner()

        for value in (
            None,
            0,
            1,
            "true",
            "false",
            [],
            {},
        ):

            with self.subTest(value=value):

                self.assert_error(
                    "invalid_unassigned_prizes_approval",
                    self.finalize,
                    allow_unassigned_prizes=value,
                )

        self.assert_not_finalized()

    def test_reason_requires_string(self):

        self.make_winner()

        for value in (
            None,
            True,
            123,
            [],
            {},
        ):

            with self.subTest(value=value):

                self.assert_error(
                    "invalid_finalization_reason",
                    self.finalize,
                    reason=value,
                )

        self.assert_not_finalized()

    def test_reason_above_maximum_length_is_rejected(self):

        self.make_winner()

        self.assert_error(
            "invalid_finalization_reason",
            self.finalize,
            reason="a" * 2001,
        )

        self.assert_not_finalized()

    def test_maximum_reason_length_is_accepted(self):

        self.make_winner()

        reason = "a" * 2000

        self.finalize(reason=reason)

        self.assertEqual(
            self.get_audit()["reason"],
            reason,
        )

    def test_reason_is_trimmed(self):

        self.make_winner()

        self.finalize(
            reason="  Results verified.  ",
        )

        self.assertEqual(
            self.get_audit()["reason"],
            "Results verified.",
        )


# =========================================================
# ACTIVE WINNER VALIDATION
# =========================================================

class ResultsWinnerValidationTests(ResultsTestCase):

    def test_confirmed_published_winner_is_valid(self):

        winner = self.make_winner()

        self.assertIsNone(
            validate_active_winners(
                contest=self.contest,
                winners=[winner],
            ),
        )

    def test_delivered_published_winner_is_valid(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        self.assertIsNone(
            validate_active_winners(
                contest=self.contest,
                winners=[winner],
            ),
        )

    def test_selected_winner_blocks_finalization(self):

        self.make_winner(
            status=Status.SELECTED,
            published=False,
        )

        self.assert_error(
            "winner_not_confirmed",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_contacted_winner_blocks_finalization(self):

        self.make_winner(
            status=Status.CONTACTED,
            published=False,
        )

        self.assert_error(
            "winner_not_confirmed",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_unpublished_winner_blocks_finalization(self):

        self.make_winner(
            published=False,
        )

        self.assert_error(
            "winner_not_published",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_missing_publication_date_is_rejected(self):

        self.make_winner(
            published_at=None,
        )

        self.assert_error(
            "winner_not_published",
            self.finalize,
        )

    def test_future_publication_date_is_rejected(self):

        self.make_winner(
            published_at=(
                timezone.now()
                + timedelta(days=1)
            ),
        )

        self.assert_error(
            "winner_not_published",
            self.finalize,
        )

    def test_publication_before_contest_end_is_rejected(self):

        self.make_winner(
            published_at=(
                self.contest.ends_at
                - timedelta(seconds=1)
            ),
        )

        self.assert_error(
            "winner_not_published",
            self.finalize,
        )

    def test_publication_at_contest_end_is_accepted(self):

        self.make_winner(
            published_at=self.contest.ends_at,
        )

        result = self.finalize()

        self.assertTrue(
            result.results_are_finalized,
        )

    def test_ineligible_winner_blocks_finalization(self):

        winner = self.make_winner()

        winner.participation.is_eligible = False

        winner.participation.save(
            update_fields=["is_eligible"],
        )

        self.assert_error(
            "winner_not_eligible",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_rules_acceptance_is_required(self):

        winner = self.make_winner()

        # Defensive in-memory validation.
        # Database constraints normally prevent this.

        winner.participation.accepted_rules = False

        self.assert_error(
            "winner_not_eligible",
            validate_active_winners,
            contest=self.contest,
            winners=[winner],
        )

    def test_inactive_confirmed_winner_is_rejected(self):

        winner = self.make_winner()

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.assert_error(
            "inactive_participant",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_inactive_delivered_winner_is_accepted(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        result = self.finalize()

        self.assertTrue(
            result.results_are_finalized,
        )

    def test_ineligible_delivered_winner_is_rejected(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        winner.participation.is_eligible = False

        winner.participation.save(
            update_fields=["is_eligible"],
        )

        self.assert_error(
            "winner_not_eligible",
            self.finalize,
        )

    def test_duplicate_active_participation_is_rejected(self):

        winner = self.make_winner()

        # The database prevents duplicate active winners.
        # Exercise the defensive validator directly.

        self.assert_error(
            "duplicate_active_winner",
            validate_active_winners,
            contest=self.contest,
            winners=[winner, winner],
        )

    def test_foreign_participation_is_rejected(self):

        winner = self.make_winner()

        winner.participation = (
            create_eligible_participation(
                contest=create_completed_contest(),
            )
        )

        self.assert_error(
            "invalid_winner_contest",
            validate_active_winners,
            contest=self.contest,
            winners=[winner],
        )

    def test_foreign_prize_is_rejected(self):

        winner = self.make_winner()

        winner.prize = create_prize(
            contest=create_completed_contest(),
        )

        self.assert_error(
            "invalid_winner_contest",
            validate_active_winners,
            contest=self.contest,
            winners=[winner],
        )

    def test_foreign_draw_is_rejected(self):

        winner = self.make_winner()

        winner.draw = create_draw(
            contest=create_completed_contest(),
        )

        self.assert_error(
            "invalid_winner_contest",
            validate_active_winners,
            contest=self.contest,
            winners=[winner],
        )

    def test_disqualified_winner_is_excluded(self):

        disqualified = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        active = self.make_winner()

        self.finalize()

        audit = self.get_audit()

        self.assertEqual(
            audit["active_winner_ids"],
            [active.pk],
        )

        self.assertNotIn(
            disqualified.pk,
            audit["active_winner_ids"],
        )


# =========================================================
# DELIVERY DATE VALIDATION
# =========================================================

class ResultsDeliveryValidationTests(ResultsTestCase):

    def test_delivered_winner_requires_delivery_date(self):

        self.make_winner(
            status=Status.DELIVERED,
            delivered_at=None,
        )

        self.assert_error(
            "invalid_delivery_date",
            self.finalize,
        )

    def test_future_delivery_date_is_rejected(self):

        self.make_winner(
            status=Status.DELIVERED,
            delivered_at=(
                timezone.now()
                + timedelta(days=1)
            ),
        )

        self.assert_error(
            "invalid_delivery_date",
            self.finalize,
        )

    def test_delivery_before_contest_end_is_rejected(self):

        self.make_winner(
            status=Status.DELIVERED,
            delivered_at=(
                self.contest.ends_at
                - timedelta(seconds=1)
            ),
        )

        self.assert_error(
            "invalid_delivery_date",
            self.finalize,
        )

    def test_confirmed_winner_cannot_have_delivery_date(self):

        self.make_winner(
            status=Status.CONFIRMED,
            delivered_at=timezone.now(),
        )

        self.assert_error(
            "invalid_delivery_date",
            self.finalize,
        )

    def test_delivery_before_publication_is_accepted(self):

        self.make_winner(
            status=Status.DELIVERED,
            delivered_at=(
                timezone.now()
                - timedelta(hours=1)
            ),
        )

        result = self.finalize()

        self.assertTrue(
            result.results_are_finalized,
        )


# =========================================================
# PRIZE ALLOCATION VALIDATION
# =========================================================

class ResultsPrizeAllocationTests(ResultsTestCase):

    def test_contest_without_prizes_is_rejected(self):

        self.prize.delete()

        self.assert_error(
            "contest_has_no_prizes",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_complete_prize_allocation(self):

        winner = self.make_winner()

        result = validate_prize_allocation(
            prizes=[self.prize],
            winners=[winner],
        )

        self.assertEqual(
            result["total_prizes"],
            1,
        )

        self.assertEqual(
            result["allocated_prizes"],
            1,
        )

        self.assertEqual(
            result["unassigned_prizes"],
            0,
        )

    def test_partial_prize_allocation(self):

        self.set_prize_quantity(3)

        winner = self.make_winner()

        result = validate_prize_allocation(
            prizes=[self.prize],
            winners=[winner],
        )

        self.assertEqual(
            result["total_prizes"],
            3,
        )

        self.assertEqual(
            result["allocated_prizes"],
            1,
        )

        self.assertEqual(
            result["unassigned_prizes"],
            2,
        )

    def test_prize_overallocation_is_rejected(self):

        self.make_winner()

        self.make_winner()

        self.assert_error(
            "prize_overallocated",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_invalid_prize_quantity_is_rejected(self):

        # Database constraints normally prevent this.

        self.prize.quantity = 0

        self.assert_error(
            "invalid_prize_quantity",
            validate_prize_allocation,
            prizes=[self.prize],
            winners=[],
        )

    def test_unknown_allocated_prize_is_rejected(self):

        winner = self.make_winner()

        another_prize = create_prize(
            contest=self.contest,
        )

        self.assert_error(
            "invalid_winner_prize",
            validate_prize_allocation,
            prizes=[another_prize],
            winners=[winner],
        )

    def test_multiple_prizes_are_counted_correctly(self):

        self.set_prize_quantity(2)

        second_prize = create_prize(
            contest=self.contest,
            quantity=3,
        )

        winners = [
            self.make_winner(),
            self.make_winner(),
            self.make_winner(
                prize=second_prize,
            ),
        ]

        result = validate_prize_allocation(
            prizes=[
                self.prize,
                second_prize,
            ],
            winners=winners,
        )

        self.assertEqual(
            result["total_prizes"],
            5,
        )

        self.assertEqual(
            result["allocated_prizes"],
            3,
        )

        self.assertEqual(
            result["unassigned_prizes"],
            2,
        )

        self.assertEqual(
            result["prizes"][0]["allocated"],
            2,
        )

        self.assertEqual(
            result["prizes"][1]["allocated"],
            1,
        )

    def test_disqualified_winner_does_not_consume_prize(self):

        self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        self.make_winner()

        self.finalize()

        audit = self.get_audit()

        self.assertEqual(
            audit["allocated_prizes"],
            1,
        )

        self.assertEqual(
            audit["unassigned_prizes"],
            0,
        )


# =========================================================
# UNASSIGNED PRIZE APPROVAL
# =========================================================

class ResultsUnassignedPrizeTests(ResultsTestCase):

    def test_unassigned_prizes_require_explicit_approval(self):

        self.set_prize_quantity(2)

        self.make_winner()

        self.assert_error(
            "unassigned_prizes",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_reason_alone_is_not_sufficient(self):

        self.set_prize_quantity(2)

        self.make_winner()

        self.assert_error(
            "unassigned_prizes",
            self.finalize,
            reason="Not enough eligible participants.",
        )

    def test_approval_requires_non_empty_reason(self):

        self.set_prize_quantity(2)

        self.make_winner()

        for reason in ("", " ", "\n\t"):

            with self.subTest(reason=reason):

                self.assert_error(
                    "finalization_reason_required",
                    self.finalize,
                    allow_unassigned_prizes=True,
                    reason=reason,
                )

        self.assert_not_finalized()

    def test_approved_unassigned_prizes_are_accepted(self):

        self.set_prize_quantity(3)

        self.make_winner()

        result = self.finalize(
            allow_unassigned_prizes=True,
            reason="Only one eligible winner.",
        )

        self.assertTrue(
            result.results_are_finalized,
        )

        audit = self.get_audit()

        self.assertEqual(
            audit["unassigned_prizes"],
            2,
        )

        self.assertTrue(
            audit["allow_unassigned_prizes"],
        )

        self.assertEqual(
            audit["reason"],
            "Only one eligible winner.",
        )

    def test_zero_winners_requires_explicit_approval(self):

        self.assert_error(
            "unassigned_prizes",
            self.finalize,
        )

        self.assert_not_finalized()

    def test_zero_winners_can_be_finalized_with_approval(self):

        result = self.finalize(
            allow_unassigned_prizes=True,
            reason="No eligible participants.",
        )

        self.assertTrue(
            result.results_are_finalized,
        )

        audit = self.get_audit()

        self.assertEqual(
            audit["active_winners_count"],
            0,
        )

        self.assertEqual(
            audit["active_winner_ids"],
            [],
        )

        self.assertEqual(
            audit["allocated_prizes"],
            0,
        )

        self.assertEqual(
            audit["unassigned_prizes"],
            1,
        )

    def test_approval_does_not_bypass_winner_validation(self):

        self.make_winner(
            status=Status.SELECTED,
            published=False,
        )

        self.assert_error(
            "winner_not_confirmed",
            self.finalize,
            allow_unassigned_prizes=True,
            reason="Administrative approval.",
        )

        self.assert_not_finalized()

    def test_approval_does_not_bypass_overallocation(self):

        self.make_winner()

        self.make_winner()

        self.assert_error(
            "prize_overallocated",
            self.finalize,
            allow_unassigned_prizes=True,
            reason="Administrative approval.",
        )

        self.assert_not_finalized()


# =========================================================
# SUCCESSFUL FINALIZATION
# =========================================================

class ResultsFinalizationTests(ResultsTestCase):

    def test_results_are_officially_finalized(self):

        self.make_winner()

        result = self.finalize()

        self.contest.refresh_from_db()

        self.assertIsNotNone(
            self.contest.results_finalized_at,
        )

        self.assertEqual(
            self.contest.results_finalized_by_id,
            self.admin.pk,
        )

        self.assertTrue(
            self.contest.results_are_finalized,
        )

        self.assertEqual(
            result.pk,
            self.contest.pk,
        )

    def test_contest_remains_completed(self):

        self.make_winner()

        self.finalize()

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.status,
            Contest.Status.COMPLETED,
        )

    def test_finalization_does_not_modify_winner(self):

        winner = self.make_winner()

        original_status = winner.status

        original_publication = winner.published_at

        original_notes = winner.notes

        self.finalize()

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            original_status,
        )

        self.assertEqual(
            winner.published_at,
            original_publication,
        )

        self.assertEqual(
            winner.notes,
            original_notes,
        )

    def test_finalization_creates_results_notification_job(self):

        self.make_winner()

        self.finalize()

        job = self.results_jobs().get()

        self.assertEqual(
            job.status,
            JobStatus.PENDING,
        )

        self.assertEqual(
            job.processed_count,
            0,
        )

        self.assertEqual(
            job.last_participation_id,
            0,
        )

    def test_finalization_does_not_notify_synchronously(self):

        winner = self.make_winner()

        self.finalize()

        self.assertFalse(
            Notification.objects.filter(
                user_id=winner.participation.user_id,
                notification_type="contest_results",
            ).exists(),
        )

        self.assertEqual(
            self.results_jobs().count(),
            1,
        )


# =========================================================
# FINALIZATION AUDIT
# =========================================================

class ResultsAuditTests(ResultsTestCase):

    def test_existing_draw_audit_is_preserved(self):

        self.make_winner()

        original_audit = dict(
            self.draw.audit_data,
        )

        self.finalize()

        self.draw.refresh_from_db()

        for key, value in original_audit.items():

            self.assertEqual(
                self.draw.audit_data[key],
                value,
            )

    def test_audit_contains_official_identifiers(self):

        winner = self.make_winner()

        result = self.finalize()

        audit = self.get_audit()

        self.assertEqual(
            audit["version"],
            1,
        )

        self.assertEqual(
            audit["contest_id"],
            self.contest.pk,
        )

        self.assertEqual(
            audit["draw_id"],
            self.draw.pk,
        )

        self.assertEqual(
            audit["finalized_by_id"],
            self.admin.pk,
        )

        self.assertEqual(
            audit["finalized_at"],
            result.results_finalized_at.isoformat(),
        )

        self.assertEqual(
            audit["active_winner_ids"],
            [winner.pk],
        )

        self.assertEqual(
            audit["winner_participation_ids"],
            [winner.participation_id],
        )

    def test_audit_contains_prize_allocation(self):

        self.set_prize_quantity(2)

        self.make_winner()

        self.finalize(
            allow_unassigned_prizes=True,
            reason="Insufficient eligible participants.",
        )

        audit = self.get_audit()

        self.assertEqual(
            audit["total_prizes"],
            2,
        )

        self.assertEqual(
            audit["allocated_prizes"],
            1,
        )

        self.assertEqual(
            audit["unassigned_prizes"],
            1,
        )

        self.assertEqual(
            audit["prize_allocation"],
            [
                {
                    "prize_id": self.prize.pk,
                    "prize_name": self.prize.name,
                    "quantity": 2,
                    "allocated": 1,
                    "unassigned": 1,
                },
            ],
        )

    def test_audit_winner_ids_are_ordered(self):

        self.set_prize_quantity(3)

        winners = [
            self.make_winner(),
            self.make_winner(),
            self.make_winner(),
        ]

        self.finalize()

        self.assertEqual(
            self.get_audit()["active_winner_ids"],
            sorted(
                winner.pk
                for winner in winners
            ),
        )

    def test_invalid_draw_audit_is_rejected(self):

        self.make_winner()

        self.draw.audit_data = []

        self.draw.save(
            update_fields=["audit_data"],
        )

        self.assert_error(
            "invalid_draw_audit_data",
            self.finalize,
        )

        self.contest.refresh_from_db()

        self.draw.refresh_from_db()

        self.assertIsNone(
            self.contest.results_finalized_at,
        )

        self.assertEqual(
            self.draw.audit_data,
            [],
        )

        self.assertFalse(
            self.results_jobs().exists(),
        )

    def test_existing_finalization_audit_is_not_overwritten(self):

        self.make_winner()

        original_audit = {
            "results_finalization": {
                "version": 1,
                "reason": "Historical audit.",
            },
        }

        self.draw.audit_data = original_audit

        self.draw.save(
            update_fields=["audit_data"],
        )

        self.assert_error(
            "finalization_audit_exists",
            self.finalize,
        )

        self.contest.refresh_from_db()

        self.draw.refresh_from_db()

        self.assertIsNone(
            self.contest.results_finalized_at,
        )

        self.assertEqual(
            self.draw.audit_data,
            original_audit,
        )

        self.assertFalse(
            self.results_jobs().exists(),
        )


# =========================================================
# FINALIZATION IDEMPOTENCY
# =========================================================

class ResultsIdempotencyTests(ResultsTestCase):

    def test_repeated_finalization_preserves_timestamp(self):

        self.make_winner()

        first = self.finalize()

        second = self.finalize()

        self.assertEqual(
            first.results_finalized_at,
            second.results_finalized_at,
        )

    def test_repeated_finalization_preserves_operator(self):

        self.make_winner()

        self.finalize()

        another_admin = create_admin()

        result = self.finalize(
            operator=another_admin,
        )

        self.assertEqual(
            result.results_finalized_by_id,
            self.admin.pk,
        )

    def test_repeated_finalization_preserves_audit(self):

        self.make_winner()

        self.finalize(
            reason="Original reason.",
        )

        original_audit = self.get_audit()

        self.finalize(
            reason="Different reason.",
        )

        self.assertEqual(
            self.get_audit(),
            original_audit,
        )

    def test_repeated_finalization_does_not_duplicate_job(self):

        self.make_winner()

        self.finalize()

        original_job = self.results_jobs().get()

        self.finalize()

        self.assertEqual(
            self.results_jobs().count(),
            1,
        )

        self.assertEqual(
            self.results_jobs().get().pk,
            original_job.pk,
        )

    def test_missing_results_job_is_recreated(self):

        self.make_winner()

        result = self.finalize()

        original_timestamp = (
            result.results_finalized_at
        )

        original_audit = self.get_audit()

        self.results_jobs().delete()

        self.assertFalse(
            self.results_jobs().exists(),
        )

        result = self.finalize()

        self.assertEqual(
            self.results_jobs().count(),
            1,
        )

        self.assertEqual(
            result.results_finalized_at,
            original_timestamp,
        )

        self.assertEqual(
            self.get_audit(),
            original_audit,
        )

    def test_existing_job_progress_is_preserved(self):

        winner = self.make_winner()

        self.finalize()

        job = self.results_jobs().get()

        job.processed_count = 1

        job.created_count = 1

        job.last_participation_id = (
            winner.participation_id
        )

        job.attempts = 1

        job.started_at = timezone.now()

        job.save()

        self.finalize()

        job.refresh_from_db()

        self.assertEqual(
            job.processed_count,
            1,
        )

        self.assertEqual(
            job.created_count,
            1,
        )

        self.assertEqual(
            job.last_participation_id,
            winner.participation_id,
        )

        self.assertEqual(
            job.attempts,
            1,
        )

    def test_completed_job_is_not_reset(self):

        winner = self.make_winner()

        self.finalize()

        job = self.results_jobs().get()

        job.status = JobStatus.COMPLETED

        job.started_at = (
            timezone.now()
            - timedelta(seconds=10)
        )

        job.completed_at = timezone.now()

        job.attempts = 1

        job.processed_count = 1

        job.created_count = 1

        job.last_participation_id = (
            winner.participation_id
        )

        job.save()

        original_completed_at = job.completed_at

        self.finalize()

        job.refresh_from_db()

        self.assertEqual(
            job.status,
            JobStatus.COMPLETED,
        )

        self.assertEqual(
            job.completed_at,
            original_completed_at,
        )

        self.assertEqual(
            job.processed_count,
            1,
        )

    def test_future_finalization_date_is_rejected(self):

        self.contest.results_finalized_at = (
            timezone.now()
            + timedelta(days=1)
        )

        self.contest.save(
            update_fields=[
                "results_finalized_at",
            ],
        )

        self.assert_error(
            "invalid_finalization_date",
            self.finalize,
        )

        self.assertFalse(
            self.results_jobs().exists(),
        )

    def test_idempotency_does_not_bypass_permissions(self):

        self.make_winner()

        self.finalize()

        self.assert_error(
            "permission_denied",
            self.finalize,
            operator=create_user(),
        )


# =========================================================
# TRANSACTION ROLLBACK
# =========================================================

class ResultsRollbackTests(ResultsTestCase):

    def test_contest_save_failure_rolls_back_finalization(self):

        self.make_winner()

        with patch(
            "contests.services.results.Contest.save",
            side_effect=RuntimeError(
                "Contest storage failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.finalize()

        self.assert_not_finalized()

    def test_audit_save_failure_rolls_back_finalization(self):

        self.make_winner()

        with patch(
            "contests.services.results.ContestDraw.save",
            side_effect=RuntimeError(
                "Audit storage failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.finalize()

        self.assert_not_finalized()

    def test_job_creation_failure_rolls_back_finalization(self):

        self.make_winner()

        with patch(
            "contests.services.notification_jobs."
            "create_notification_job",
            side_effect=RuntimeError(
                "Notification job storage failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.finalize()

        self.assert_not_finalized()

    def test_failure_after_job_creation_rolls_back_everything(self):

        self.make_winner()

        from contests.services.notification_jobs import (
            create_notification_job,
        )

        def create_job_then_fail(**kwargs):

            create_notification_job(
                **kwargs,
            )

            raise RuntimeError(
                "Failure after job creation.",
            )

        with patch(
            "contests.services.notification_jobs."
            "create_notification_job",
            side_effect=create_job_then_fail,
        ):

            with self.assertRaises(RuntimeError):

                self.finalize()

        self.assert_not_finalized()

    def test_finalization_can_be_retried_after_failure(self):

        self.make_winner()

        with patch(
            "contests.services.notification_jobs."
            "create_notification_job",
            side_effect=RuntimeError(
                "Temporary failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.finalize()

        self.assert_not_finalized()

        result = self.finalize()

        self.assertTrue(
            result.results_are_finalized,
        )

        self.assertEqual(
            self.results_jobs().count(),
            1,
        )


# =========================================================
# RESULTS NOTIFICATION BATCHES
# =========================================================

class ResultsNotificationBatchTests(ResultsTestCase):

    def setUp(self):

        self.finalized_contest = (
            create_finalized_contest()
        )

    def process(self, **overrides):

        defaults = {
            "contest_id": self.finalized_contest.pk,
        }

        defaults.update(overrides)

        return process_contest_results_notifications(
            **defaults,
        )

    def notifications(self):

        return Notification.objects.filter(
            notification_type="contest_results",
            deduplication_key__startswith=(
                f"contest:{self.finalized_contest.pk}:"
                "results:user:"
            ),
        )

    def make_participation(self, **overrides):

        return create_eligible_participation(
            contest=self.finalized_contest,
            **overrides,
        )

    def test_invalid_batch_sizes_are_rejected(self):

        for batch_size in (
            -1,
            0,
            2001,
            True,
            False,
            1.5,
            "10",
            None,
        ):

            with self.subTest(
                batch_size=batch_size,
            ):

                self.assert_error(
                    "invalid_batch_size",
                    self.process,
                    batch_size=batch_size,
                )

    def test_invalid_cursors_are_rejected(self):

        for cursor in (
            -1,
            True,
            False,
            1.5,
            "10",
            None,
        ):

            with self.subTest(cursor=cursor):

                self.assert_error(
                    "invalid_cursor",
                    self.process,
                    after_participation_id=cursor,
                )

    def test_maximum_batch_size_is_accepted(self):

        result = self.process(
            batch_size=2000,
        )

        self.assertEqual(
            result["processed_count"],
            0,
        )

    def test_unknown_contest_is_rejected(self):

        self.assert_error(
            "contest_not_found",
            self.process,
            contest_id=-1,
        )

    def test_unfinalized_contest_is_rejected(self):

        self.assert_error(
            "results_not_finalized",
            self.process,
            contest_id=self.contest.pk,
        )

    def test_non_completed_contest_is_rejected(self):

        self.contest.status = Contest.Status.CLOSED

        self.contest.save(
            update_fields=["status"],
        )

        self.assert_error(
            "contest_not_completed",
            self.process,
            contest_id=self.contest.pk,
        )

    def test_future_finalization_is_rejected(self):

        self.finalized_contest.results_finalized_at = (
            timezone.now()
            + timedelta(days=1)
        )

        self.finalized_contest.save(
            update_fields=[
                "results_finalized_at",
            ],
        )

        self.assert_error(
            "results_not_finalized",
            self.process,
        )

    def test_empty_batch_returns_zero_counters(self):

        result = self.process()

        self.assertEqual(
            result,
            {
                "contest_id": self.finalized_contest.pk,
                "processed_count": 0,
                "created_count": 0,
                "existing_count": 0,
                "skipped_count": 0,
                "last_participation_id": 0,
                "has_more": False,
            },
        )

    def test_eligible_participant_receives_results(self):

        participation = self.make_participation()

        result = self.process()

        self.assertEqual(
            result["created_count"],
            1,
        )

        self.assertTrue(
            self.notifications().filter(
                user_id=participation.user_id,
            ).exists(),
        )

    def test_ineligible_participant_receives_results(self):

        participation = create_ineligible_participation(
            contest=self.finalized_contest,
        )

        result = self.process()

        self.assertEqual(
            result["created_count"],
            1,
        )

        self.assertTrue(
            self.notifications().filter(
                user_id=participation.user_id,
            ).exists(),
        )

    def test_inactive_participant_is_excluded(self):

        self.make_participation(
            user=create_user(
                is_active=False,
            ),
        )

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            0,
        )

        self.assertFalse(
            self.notifications().exists(),
        )

    def test_participant_without_rules_acceptance_is_excluded(self):

        create_participation(
            contest=self.finalized_contest,
            accepted_rules=False,
            is_eligible=False,
        )

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            0,
        )

        self.assertFalse(
            self.notifications().exists(),
        )

    def test_other_contest_participants_are_excluded(self):

        create_eligible_participation(
            contest=create_completed_contest(),
        )

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            0,
        )

    def test_results_notification_has_correct_key(self):

        participation = self.make_participation()

        self.process()

        notification = self.notifications().get()

        self.assertEqual(
            notification.deduplication_key,
            (
                f"contest:{self.finalized_contest.pk}:"
                f"results:user:{participation.user_id}"
            ),
        )

    def test_results_notification_has_correct_link(self):

        self.make_participation()

        self.process()

        notification = self.notifications().get()

        self.assertEqual(
            notification.link,
            (
                f"/contests/"
                f"{self.finalized_contest.slug}/winners"
            ),
        )

    def test_batch_limit_is_respected(self):

        participations = [
            self.make_participation()
            for _ in range(5)
        ]

        result = self.process(
            batch_size=2,
        )

        self.assertEqual(
            result["processed_count"],
            2,
        )

        self.assertEqual(
            result["created_count"],
            2,
        )

        self.assertEqual(
            result["last_participation_id"],
            participations[1].pk,
        )

        self.assertTrue(
            result["has_more"],
        )

        self.assertEqual(
            self.notifications().count(),
            2,
        )

    def test_cursor_pagination_processes_all_participants(self):

        participations = [
            self.make_participation()
            for _ in range(5)
        ]

        first = self.process(
            batch_size=2,
        )

        second = self.process(
            batch_size=2,
            after_participation_id=(
                first["last_participation_id"]
            ),
        )

        third = self.process(
            batch_size=2,
            after_participation_id=(
                second["last_participation_id"]
            ),
        )

        self.assertEqual(
            first["processed_count"],
            2,
        )

        self.assertEqual(
            second["processed_count"],
            2,
        )

        self.assertEqual(
            third["processed_count"],
            1,
        )

        self.assertTrue(
            first["has_more"],
        )

        self.assertTrue(
            second["has_more"],
        )

        self.assertFalse(
            third["has_more"],
        )

        self.assertEqual(
            third["last_participation_id"],
            participations[-1].pk,
        )

        self.assertEqual(
            self.notifications().count(),
            5,
        )

    def test_exact_batch_size_has_no_more_results(self):

        self.make_participation()

        self.make_participation()

        result = self.process(
            batch_size=2,
        )

        self.assertEqual(
            result["processed_count"],
            2,
        )

        self.assertFalse(
            result["has_more"],
        )

    def test_empty_batch_preserves_cursor(self):

        participation = self.make_participation()

        result = self.process(
            after_participation_id=participation.pk,
        )

        self.assertEqual(
            result["processed_count"],
            0,
        )

        self.assertEqual(
            result["last_participation_id"],
            participation.pk,
        )

        self.assertFalse(
            result["has_more"],
        )

    def test_repeated_batch_does_not_duplicate_notifications(self):

        self.make_participation()

        self.make_participation()

        first = self.process()

        second = self.process()

        self.assertEqual(
            first["created_count"],
            2,
        )

        self.assertEqual(
            second["created_count"],
            0,
        )

        self.assertEqual(
            second["existing_count"],
            2,
        )

        self.assertEqual(
            self.notifications().count(),
            2,
        )

    def test_existing_and_new_notifications_are_counted(self):

        self.make_participation()

        self.process()

        self.make_participation()

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            2,
        )

        self.assertEqual(
            result["created_count"],
            1,
        )

        self.assertEqual(
            result["existing_count"],
            1,
        )

        self.assertEqual(
            result["skipped_count"],
            0,
        )

    def test_skipped_notification_is_counted(self):

        participation = self.make_participation()

        with patch(
            "contests.services.results."
            "notify_contest_results",
            return_value=(None, False),
        ):

            result = self.process()

        self.assertEqual(
            result["processed_count"],
            1,
        )

        self.assertEqual(
            result["created_count"],
            0,
        )

        self.assertEqual(
            result["existing_count"],
            0,
        )

        self.assertEqual(
            result["skipped_count"],
            1,
        )

        self.assertEqual(
            result["last_participation_id"],
            participation.pk,
        )

    def test_notification_failure_is_propagated(self):

        self.make_participation()

        with patch(
            "contests.services.results."
            "notify_contest_results",
            side_effect=RuntimeError(
                "Temporary notification failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.process()

    def test_notification_counters_are_consistent(self):

        self.make_participation()

        self.process()

        self.make_participation()

        self.make_participation()

        result = self.process()

        self.assertEqual(
            result["processed_count"],
            (
                result["created_count"]
                + result["existing_count"]
                + result["skipped_count"]
            ),
        )