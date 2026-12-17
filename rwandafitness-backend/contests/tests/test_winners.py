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

from contests.models import Contest, Winner

from contests.services.winners import (
    validate_winner_operator,
    validate_winner_status_transition,
    validate_winner_eligibility,
    get_locked_winner,
    update_winner_status,
    mark_winner_contacted,
    confirm_winner,
    mark_winner_delivered,
    disqualify_winner,
    publish_winner,
    unpublish_winner,
    send_winner_publication_notification,
    send_prize_delivery_notification,
    send_winner_disqualification_notification,
)

from notifications.models import Notification

from .factories import (
    create_user,
    create_admin,
    create_staff,
    create_completed_contest,
    create_prize,
    create_draw,
    create_winner,
    create_eligible_participation,
)


Status = Winner.Status


# =========================================================
# SHARED TEST SETUP
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class WinnerTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = create_admin()

        cls.contest = create_completed_contest()

        cls.draw = create_draw(
            contest=cls.contest,
        )

        cls.prize = create_prize(
            contest=cls.contest,
        )

    def make_winner(
        self,
        status=Status.SELECTED,
        published=False,
        **overrides,
    ):

        defaults = {
            "draw": self.draw,
            "prize": self.prize,
            "participation": create_eligible_participation(
                contest=self.contest,
            ),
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

    def notifications(
        self,
        winner,
        notification_type,
    ):

        return Notification.objects.filter(
            user_id=winner.participation.user_id,
            notification_type=notification_type,
        )

    def finalize_contest(self):

        self.contest.results_finalized_at = timezone.now()

        self.contest.results_finalized_by = self.admin

        self.contest.save(
            update_fields=[
                "results_finalized_at",
                "results_finalized_by",
            ],
        )

    def publish(self, winner):

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            result = publish_winner(
                winner_id=winner.pk,
                operator=self.admin,
            )

        winner.refresh_from_db()

        return result

    def deliver(self, winner):

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            result = mark_winner_delivered(
                winner_id=winner.pk,
                operator=self.admin,
            )

        winner.refresh_from_db()

        return result


# =========================================================
# OPERATOR PERMISSION TESTS
# =========================================================

class WinnerPermissionTests(WinnerTestCase):

    def grant_permission(self, user):

        permission = Permission.objects.get(
            content_type__app_label="contests",
            codename="change_winner",
        )

        user.user_permissions.add(permission)

    def test_missing_operator_is_rejected(self):

        self.assert_error(
            "authentication_required",
            validate_winner_operator,
            operator=None,
        )

    def test_anonymous_operator_is_rejected(self):

        self.assert_error(
            "authentication_required",
            validate_winner_operator,
            operator=AnonymousUser(),
        )

    def test_inactive_admin_is_rejected(self):

        self.assert_error(
            "authentication_required",
            validate_winner_operator,
            operator=create_admin(is_active=False),
        )

    def test_regular_user_is_rejected(self):

        self.assert_error(
            "permission_denied",
            validate_winner_operator,
            operator=create_user(),
        )

    def test_admin_role_alone_is_not_sufficient(self):

        self.assert_error(
            "permission_denied",
            validate_winner_operator,
            operator=create_user(
                role="admin",
                is_staff=False,
                is_superuser=False,
            ),
        )

    def test_staff_without_permission_is_rejected(self):

        self.assert_error(
            "permission_denied",
            validate_winner_operator,
            operator=create_staff(),
        )

    def test_non_staff_with_permission_is_rejected(self):

        user = create_user(is_staff=False)

        self.grant_permission(user)

        self.assert_error(
            "permission_denied",
            validate_winner_operator,
            operator=user,
        )

    def test_staff_with_permission_is_authorized(self):

        staff = create_staff()

        self.grant_permission(staff)

        self.assertIsNone(
            validate_winner_operator(staff),
        )

    def test_superuser_is_authorized(self):

        self.assertIsNone(
            validate_winner_operator(self.admin),
        )

    def test_unauthorized_operations_do_not_modify_winner(self):

        winner = self.make_winner()

        user = create_user()

        operations = (
            (mark_winner_contacted, {}),
            (confirm_winner, {}),
            (mark_winner_delivered, {}),
            (publish_winner, {}),
            (
                unpublish_winner,
                {"reason": "Test"},
            ),
            (
                disqualify_winner,
                {"reason": "Test"},
            ),
        )

        for operation, kwargs in operations:

            with self.subTest(
                operation=operation.__name__,
            ):

                self.assert_error(
                    "permission_denied",
                    operation,
                    winner_id=winner.pk,
                    operator=user,
                    **kwargs,
                )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.SELECTED,
        )

        self.assertFalse(winner.is_published)

        self.assertEqual(winner.notes, "")


# =========================================================
# WINNER LOCKING TESTS
# =========================================================

class WinnerLockingTests(WinnerTestCase):

    def test_unknown_winner_is_rejected(self):

        self.assert_error(
            "winner_not_found",
            get_locked_winner,
            winner_id=-1,
        )

    def test_valid_winner_can_be_locked(self):

        winner = self.make_winner()

        locked = get_locked_winner(
            winner.pk,
        )

        self.assertEqual(
            locked.pk,
            winner.pk,
        )

    def test_non_completed_contest_is_rejected(self):

        winner = self.make_winner()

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
                    get_locked_winner,
                    winner_id=winner.pk,
                )

    def test_contest_must_have_ended(self):

        winner = self.make_winner()

        self.contest.ends_at = (
            timezone.now() + timedelta(days=1)
        )

        self.contest.draw_at = (
            self.contest.ends_at + timedelta(hours=1)
        )

        self.contest.save(
            update_fields=[
                "ends_at",
                "draw_at",
            ],
        )

        self.assert_error(
            "contest_not_ended",
            get_locked_winner,
            winner_id=winner.pk,
        )


@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class WinnerTransactionGuardTests(TransactionTestCase):

    def test_locking_requires_active_transaction(self):

        with self.assertRaisesMessage(
            RuntimeError,
            "Winner locking requires an active transaction.",
        ):

            get_locked_winner(-1)


# =========================================================
# STATUS TRANSITION MATRIX
# =========================================================

class WinnerTransitionValidationTests(WinnerTestCase):

    EXPECTED_TRANSITIONS = {
        Status.SELECTED: {
            Status.CONTACTED,
            Status.DISQUALIFIED,
        },
        Status.CONTACTED: {
            Status.CONFIRMED,
            Status.DISQUALIFIED,
        },
        Status.CONFIRMED: {
            Status.DELIVERED,
            Status.DISQUALIFIED,
        },
        Status.DELIVERED: set(),
        Status.DISQUALIFIED: set(),
    }

    def test_complete_status_transition_matrix(self):

        for current_status in Status.values:

            winner = Winner(
                status=current_status,
            )

            for new_status in Status.values:

                with self.subTest(
                    current=current_status,
                    target=new_status,
                ):

                    allowed = (
                        current_status == new_status
                        or new_status
                        in self.EXPECTED_TRANSITIONS[
                            current_status
                        ]
                    )

                    if allowed:

                        self.assertIsNone(
                            validate_winner_status_transition(
                                winner=winner,
                                new_status=new_status,
                            ),
                        )

                    else:

                        self.assert_error(
                            "invalid_status_transition",
                            validate_winner_status_transition,
                            winner=winner,
                            new_status=new_status,
                        )

    def test_invalid_status_is_rejected(self):

        winner = self.make_winner()

        self.assert_error(
            "invalid_winner_status",
            update_winner_status,
            winner_id=winner.pk,
            operator=self.admin,
            new_status="unknown",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.SELECTED,
        )


# =========================================================
# WINNER ELIGIBILITY TESTS
# =========================================================

class WinnerEligibilityTests(WinnerTestCase):

    def test_valid_winner_is_eligible(self):

        winner = self.make_winner()

        self.assertIsNone(
            validate_winner_eligibility(
                winner=winner,
            ),
        )

    def test_ineligible_participant_is_rejected(self):

        winner = self.make_winner()

        winner.participation.is_eligible = False

        winner.participation.save(
            update_fields=["is_eligible"],
        )

        self.assert_error(
            "participant_not_eligible",
            validate_winner_eligibility,
            winner=winner,
        )

    def test_rules_acceptance_is_required(self):

        winner = self.make_winner()

        # In-memory defensive validation.
        # The database normally prevents this combination.

        winner.participation.accepted_rules = False

        self.assert_error(
            "rules_not_accepted",
            validate_winner_eligibility,
            winner=winner,
        )

    def test_inactive_participant_is_rejected(self):

        winner = self.make_winner()

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.assert_error(
            "inactive_participant",
            validate_winner_eligibility,
            winner=winner,
        )

    def test_foreign_participation_is_rejected(self):

        winner = self.make_winner()

        winner.participation = (
            create_eligible_participation(
                contest=create_completed_contest(),
            )
        )

        self.assert_error(
            "invalid_winner_participation",
            validate_winner_eligibility,
            winner=winner,
        )

    def test_foreign_prize_is_rejected(self):

        winner = self.make_winner()

        winner.prize = create_prize(
            contest=create_completed_contest(),
        )

        self.assert_error(
            "invalid_winner_prize",
            validate_winner_eligibility,
            winner=winner,
        )

    def test_confirmation_revalidates_eligibility(self):

        winner = self.make_winner(
            status=Status.CONTACTED,
        )

        winner.participation.is_eligible = False

        winner.participation.save(
            update_fields=["is_eligible"],
        )

        self.assert_error(
            "participant_not_eligible",
            confirm_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.CONTACTED,
        )

    def test_inactive_participant_cannot_be_confirmed(self):

        winner = self.make_winner(
            status=Status.CONTACTED,
        )

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.assert_error(
            "inactive_participant",
            confirm_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )


# =========================================================
# WINNER LIFECYCLE TESTS
# =========================================================

class WinnerLifecycleTests(WinnerTestCase):

    def test_selected_winner_can_be_contacted(self):

        winner = self.make_winner()

        mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.CONTACTED,
        )

    def test_contacted_winner_can_be_confirmed(self):

        winner = self.make_winner(
            status=Status.CONTACTED,
        )

        confirm_winner(
            winner_id=winner.pk,
            operator=self.admin,
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.CONFIRMED,
        )

        self.assertFalse(winner.is_published)

    def test_confirmed_winner_can_receive_prize(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.deliver(winner)

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )

        self.assertIsNotNone(
            winner.delivered_at,
        )

    def test_complete_winner_lifecycle(self):

        winner = self.make_winner()

        mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
        )

        confirm_winner(
            winner_id=winner.pk,
            operator=self.admin,
        )

        self.publish(winner)

        self.deliver(winner)

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )

        self.assertTrue(winner.is_published)

        self.assertIsNotNone(winner.published_at)

        self.assertIsNotNone(winner.delivered_at)

        self.assertLessEqual(
            winner.published_at,
            winner.delivered_at,
        )

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner",
            ).count(),
            1,
        )

        self.assertEqual(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).count(),
            1,
        )

    def test_selected_winner_cannot_skip_confirmation(self):

        winner = self.make_winner()

        self.assert_error(
            "invalid_status_transition",
            confirm_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.SELECTED,
        )

    def test_delivered_winner_is_terminal(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        self.assert_error(
            "invalid_status_transition",
            disqualify_winner,
            winner_id=winner.pk,
            operator=self.admin,
            reason="Test disqualification.",
        )

    def test_disqualified_winner_is_terminal(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
        )

        self.assert_error(
            "invalid_status_transition",
            confirm_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )

    def test_repeated_status_update_preserves_notes(self):

        winner = self.make_winner()

        mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
            reason="First contact.",
        )

        winner.refresh_from_db()

        original_notes = winner.notes

        mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Repeated contact.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.notes,
            original_notes,
        )

    def test_repeated_delivery_preserves_timestamp(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.deliver(winner)

        original_timestamp = winner.delivered_at

        original_notes = winner.notes

        self.deliver(winner)

        self.assertEqual(
            winner.delivered_at,
            original_timestamp,
        )

        self.assertEqual(
            winner.notes,
            original_notes,
        )

    def test_actual_delivery_can_be_recorded_for_inactive_user(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.deliver(winner)

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )

    def test_actual_delivery_can_be_recorded_after_eligibility_loss(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        winner.participation.is_eligible = False

        winner.participation.save(
            update_fields=["is_eligible"],
        )

        self.deliver(winner)

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )


# =========================================================
# WINNER AUDIT TESTS
# =========================================================

class WinnerAuditTests(WinnerTestCase):

    def test_status_change_preserves_existing_notes(self):

        winner = self.make_winner(
            notes="Initial audit note.",
        )

        mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Contacted by telephone.",
        )

        winner.refresh_from_db()

        self.assertIn(
            "Initial audit note.",
            winner.notes,
        )

        self.assertIn(
            "Action: STATUS_CHANGED: selected -> contacted",
            winner.notes,
        )

        self.assertIn(
            f"Operator ID: {self.admin.pk}",
            winner.notes,
        )

        self.assertIn(
            "Reason: Contacted by telephone.",
            winner.notes,
        )

    def test_reason_is_trimmed(self):

        winner = self.make_winner()

        mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
            reason="  Telephone contact.  ",
        )

        winner.refresh_from_db()

        self.assertTrue(
            winner.notes.endswith(
                "Reason: Telephone contact.",
            ),
        )

    def test_reason_above_limit_is_rejected(self):

        winner = self.make_winner()

        self.assert_error(
            "invalid_winner_reason",
            mark_winner_contacted,
            winner_id=winner.pk,
            operator=self.admin,
            reason="a" * 2001,
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.SELECTED,
        )

    def test_maximum_reason_length_is_accepted(self):

        winner = self.make_winner()

        reason = "a" * 2000

        mark_winner_contacted(
            winner_id=winner.pk,
            operator=self.admin,
            reason=reason,
        )

        winner.refresh_from_db()

        self.assertIn(reason, winner.notes)


# =========================================================
# WINNER PUBLICATION TESTS
# =========================================================

class WinnerPublicationTests(WinnerTestCase):

    def test_confirmed_winner_can_be_published(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.assertTrue(winner.is_published)

        self.assertIsNotNone(winner.published_at)

        self.assertEqual(
            winner.status,
            Status.CONFIRMED,
        )

    def test_delivered_winner_can_be_published(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        self.publish(winner)

        self.assertTrue(winner.is_published)

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )

    def test_non_publishable_statuses_are_rejected(self):

        for status in (
            Status.SELECTED,
            Status.CONTACTED,
            Status.DISQUALIFIED,
        ):

            with self.subTest(status=status):

                winner = self.make_winner(
                    status=status,
                )

                self.assert_error(
                    "winner_not_publishable",
                    publish_winner,
                    winner_id=winner.pk,
                    operator=self.admin,
                )

                winner.refresh_from_db()

                self.assertFalse(
                    winner.is_published,
                )

    def test_publication_revalidates_eligibility(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        winner.participation.is_eligible = False

        winner.participation.save(
            update_fields=["is_eligible"],
        )

        self.assert_error(
            "participant_not_eligible",
            publish_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )

    def test_inactive_participant_cannot_be_published(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.assert_error(
            "inactive_participant",
            publish_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )

    def test_publication_creates_audit_note(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.assertIn(
            "Action: WINNER_PUBLISHED",
            winner.notes,
        )

        self.assertIn(
            f"Operator ID: {self.admin.pk}",
            winner.notes,
        )

    def test_repeated_publication_preserves_timestamp_and_notes(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        original_timestamp = winner.published_at

        original_notes = winner.notes

        self.publish(winner)

        self.assertEqual(
            winner.published_at,
            original_timestamp,
        )

        self.assertEqual(
            winner.notes,
            original_notes,
        )

    def test_publication_does_not_finalize_contest(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.contest.refresh_from_db()

        self.assertIsNone(
            self.contest.results_finalized_at,
        )


# =========================================================
# WINNER UNPUBLICATION TESTS
# =========================================================

class WinnerUnpublicationTests(WinnerTestCase):

    def test_published_winner_can_be_unpublished(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        unpublish_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Publication correction.",
        )

        winner.refresh_from_db()

        self.assertFalse(winner.is_published)

        self.assertIsNone(winner.published_at)

        self.assertEqual(
            winner.status,
            Status.CONFIRMED,
        )

    def test_unpublication_requires_reason(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        for reason in ("", " ", None):

            with self.subTest(reason=reason):

                self.assert_error(
                    "unpublication_reason_required",
                    unpublish_winner,
                    winner_id=winner.pk,
                    operator=self.admin,
                    reason=reason,
                )

        winner.refresh_from_db()

        self.assertTrue(winner.is_published)

    def test_unpublication_reason_length_is_validated(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.assert_error(
            "invalid_winner_reason",
            unpublish_winner,
            winner_id=winner.pk,
            operator=self.admin,
            reason="a" * 2001,
        )

    def test_unpublication_creates_audit_note(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        unpublish_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Correction required.",
        )

        winner.refresh_from_db()

        self.assertIn(
            "Action: WINNER_UNPUBLISHED",
            winner.notes,
        )

        self.assertIn(
            "Reason: Correction required.",
            winner.notes,
        )

    def test_unpublication_is_idempotent(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        unpublish_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="First correction.",
        )

        winner.refresh_from_db()

        original_notes = winner.notes

        unpublish_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Second correction.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.notes,
            original_notes,
        )

    def test_unpublication_preserves_delivery_timestamp(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
            published=True,
        )

        delivered_at = winner.delivered_at

        unpublish_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Publication correction.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )

        self.assertEqual(
            winner.delivered_at,
            delivered_at,
        )

    def test_winner_can_be_republished(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        unpublish_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Temporary correction.",
        )

        self.publish(winner)

        self.assertTrue(winner.is_published)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner",
            ).count(),
            1,
        )


# =========================================================
# WINNER DISQUALIFICATION TESTS
# =========================================================

class WinnerDisqualificationTests(WinnerTestCase):

    def test_supported_statuses_can_be_disqualified(self):

        for status in (
            Status.SELECTED,
            Status.CONTACTED,
            Status.CONFIRMED,
        ):

            with self.subTest(status=status):

                winner = self.make_winner(
                    status=status,
                )

                disqualify_winner(
                    winner_id=winner.pk,
                    operator=self.admin,
                    reason="Winner unavailable.",
                )

                winner.refresh_from_db()

                self.assertEqual(
                    winner.status,
                    Status.DISQUALIFIED,
                )

    def test_disqualification_requires_reason(self):

        winner = self.make_winner()

        for reason in ("", " ", "\n\t", None):

            with self.subTest(reason=reason):

                self.assert_error(
                    "disqualification_reason_required",
                    disqualify_winner,
                    winner_id=winner.pk,
                    operator=self.admin,
                    reason=reason,
                )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.SELECTED,
        )

    def test_disqualification_reason_length_is_validated(self):

        winner = self.make_winner()

        self.assert_error(
            "invalid_winner_reason",
            disqualify_winner,
            winner_id=winner.pk,
            operator=self.admin,
            reason="a" * 2001,
        )

    def test_disqualification_removes_publication(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        disqualify_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Eligibility verification failed.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.DISQUALIFIED,
        )

        self.assertFalse(winner.is_published)

        self.assertIsNone(winner.published_at)

    def test_ineligible_winner_can_be_disqualified(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        winner.participation.is_eligible = False

        winner.participation.save(
            update_fields=["is_eligible"],
        )

        disqualify_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Participant no longer eligible.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.DISQUALIFIED,
        )

    def test_inactive_winner_can_be_disqualified(self):

        winner = self.make_winner()

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        disqualify_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Inactive participant.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.DISQUALIFIED,
        )

    def test_disqualification_preserves_audit_history(self):

        winner = self.make_winner(
            notes="Previous audit.",
        )

        disqualify_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Winner unavailable.",
        )

        winner.refresh_from_db()

        self.assertIn(
            "Previous audit.",
            winner.notes,
        )

        self.assertIn(
            "Action: STATUS_CHANGED: selected -> disqualified",
            winner.notes,
        )

        self.assertIn(
            "Reason: Winner unavailable.",
            winner.notes,
        )

    def test_repeated_disqualification_preserves_notes(self):

        winner = self.make_winner()

        disqualify_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="First reason.",
        )

        winner.refresh_from_db()

        original_notes = winner.notes

        disqualify_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Second reason.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.notes,
            original_notes,
        )


# =========================================================
# RESULTS FINALIZATION PROTECTION
# =========================================================

class FinalizedWinnerTests(WinnerTestCase):

    def test_finalized_winner_cannot_be_disqualified(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.finalize_contest()

        self.assert_error(
            "results_already_finalized",
            disqualify_winner,
            winner_id=winner.pk,
            operator=self.admin,
            reason="Attempted modification.",
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.CONFIRMED,
        )

        self.assertTrue(winner.is_published)

    def test_finalized_winner_cannot_be_unpublished(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.finalize_contest()

        self.assert_error(
            "results_already_finalized",
            unpublish_winner,
            winner_id=winner.pk,
            operator=self.admin,
            reason="Attempted modification.",
        )

    def test_new_publication_is_blocked_after_finalization(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.finalize_contest()

        self.assert_error(
            "results_already_finalized",
            publish_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )

    def test_confirmation_is_blocked_after_finalization(self):

        winner = self.make_winner(
            status=Status.CONTACTED,
        )

        self.finalize_contest()

        self.assert_error(
            "results_already_finalized",
            confirm_winner,
            winner_id=winner.pk,
            operator=self.admin,
        )

    def test_published_winner_can_receive_prize_after_finalization(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.finalize_contest()

        finalized_at = self.contest.results_finalized_at

        self.deliver(winner)

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )

        self.assertIsNotNone(winner.delivered_at)

        self.contest.refresh_from_db()

        self.assertEqual(
            self.contest.results_finalized_at,
            finalized_at,
        )

    def test_unpublished_winner_cannot_receive_prize_after_finalization(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.finalize_contest()

        self.assert_error(
            "results_already_finalized",
            mark_winner_delivered,
            winner_id=winner.pk,
            operator=self.admin,
        )

    def test_repeated_publication_is_allowed_after_finalization(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.finalize_contest()

        original_timestamp = winner.published_at

        self.publish(winner)

        self.assertEqual(
            winner.published_at,
            original_timestamp,
        )

    def test_repeated_delivery_is_allowed_after_finalization(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
            published=True,
        )

        self.finalize_contest()

        original_timestamp = winner.delivered_at

        self.deliver(winner)

        self.assertEqual(
            winner.delivered_at,
            original_timestamp,
        )

    def test_repeated_status_is_allowed_after_finalization(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.finalize_contest()

        original_notes = winner.notes

        confirm_winner(
            winner_id=winner.pk,
            operator=self.admin,
        )

        winner.refresh_from_db()

        self.assertEqual(
            winner.notes,
            original_notes,
        )


# =========================================================
# PUBLICATION NOTIFICATION TESTS
# =========================================================

class WinnerPublicationNotificationTests(WinnerTestCase):

    def test_confirmation_does_not_notify_winner(self):

        winner = self.make_winner(
            status=Status.CONTACTED,
        )

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            confirm_winner(
                winner_id=winner.pk,
                operator=self.admin,
            )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner",
            ).exists(),
        )

    def test_publication_notification_runs_after_commit(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        with self.captureOnCommitCallbacks(
            execute=True,
        ) as callbacks:

            publish_winner(
                winner_id=winner.pk,
                operator=self.admin,
            )

            self.assertFalse(
                self.notifications(
                    winner,
                    "contest_winner",
                ).exists(),
            )

        self.assertEqual(len(callbacks), 1)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner",
            ).count(),
            1,
        )

    def test_publication_notification_has_correct_key(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        notification = self.notifications(
            winner,
            "contest_winner",
        ).get()

        self.assertEqual(
            notification.deduplication_key,
            (
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:published"
            ),
        )

    def test_publication_notification_has_correct_link(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        notification = self.notifications(
            winner,
            "contest_winner",
        ).get()

        self.assertEqual(
            notification.link,
            "/my-participations",
        )

    def test_repeated_publication_does_not_duplicate_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.publish(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner",
            ).count(),
            1,
        )

    def test_repeated_publication_repairs_missing_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner",
            ).exists(),
        )

        self.publish(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner",
            ).count(),
            1,
        )

    def test_unpublished_winner_does_not_receive_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        send_winner_publication_notification(
            winner_id=winner.pk,
        )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner",
            ).exists(),
        )

    def test_unpublication_before_callback_prevents_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            publish_winner(
                winner_id=winner.pk,
                operator=self.admin,
            )

            unpublish_winner(
                winner_id=winner.pk,
                operator=self.admin,
                reason="Correction before notification.",
            )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner",
            ).exists(),
        )

    def test_disqualification_before_callback_prevents_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            publish_winner(
                winner_id=winner.pk,
                operator=self.admin,
            )

            disqualify_winner(
                winner_id=winner.pk,
                operator=self.admin,
                reason="Eligibility correction.",
            )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner",
            ).exists(),
        )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).exists(),
        )

    def test_inactive_user_does_not_receive_publication_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        with self.assertLogs(
            "contests.services.winners",
            level="ERROR",
        ):

            send_winner_publication_notification(
                winner_id=winner.pk,
            )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner",
            ).exists(),
        )

    def test_publication_notification_failure_preserves_publication(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        with patch(
            "contests.services.winners.notify_contest_winner",
            side_effect=RuntimeError(
                "Temporary notification failure.",
            ),
        ):

            with self.assertLogs(
                "contests.services.winners",
                level="ERROR",
            ):

                self.publish(winner)

        self.assertTrue(winner.is_published)

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner",
            ).exists(),
        )

        self.publish(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner",
            ).count(),
            1,
        )


# =========================================================
# PRIZE DELIVERY NOTIFICATION TESTS
# =========================================================

class PrizeDeliveryNotificationTests(WinnerTestCase):

    def test_published_winner_receives_delivery_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.deliver(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).count(),
            1,
        )

    def test_unpublished_winner_does_not_receive_delivery_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.deliver(winner)

        self.assertFalse(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).exists(),
        )

    def test_publication_after_delivery_creates_both_notifications(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.deliver(winner)

        self.publish(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner",
            ).count(),
            1,
        )

        self.assertEqual(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).count(),
            1,
        )

    def test_delivery_notification_has_correct_key(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.deliver(winner)

        notification = self.notifications(
            winner,
            "contest_prize_delivered",
        ).get()

        self.assertEqual(
            notification.deduplication_key,
            (
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:delivered"
            ),
        )

    def test_repeated_delivery_does_not_duplicate_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.deliver(winner)

        self.deliver(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).count(),
            1,
        )

    def test_repeated_delivery_repairs_missing_notification(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
            published=True,
        )

        self.deliver(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).count(),
            1,
        )

    def test_confirmed_winner_does_not_receive_delivery_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        send_prize_delivery_notification(
            winner_id=winner.pk,
        )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).exists(),
        )

    def test_delivery_notification_failure_preserves_delivery(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        with patch(
            "contests.services.winners."
            "notify_contest_prize_delivered",
            side_effect=RuntimeError(
                "Temporary notification failure.",
            ),
        ):

            with self.assertLogs(
                "contests.services.winners",
                level="ERROR",
            ):

                self.deliver(winner)

        self.assertEqual(
            winner.status,
            Status.DELIVERED,
        )

        self.assertIsNotNone(winner.delivered_at)

        self.assertFalse(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).exists(),
        )

        self.deliver(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_prize_delivered",
            ).count(),
            1,
        )


# =========================================================
# DISQUALIFICATION NOTIFICATION TESTS
# =========================================================

class DisqualificationNotificationTests(WinnerTestCase):

    def disqualify(self, winner):

        result = disqualify_winner(
            winner_id=winner.pk,
            operator=self.admin,
            reason="Winner no longer eligible.",
        )

        winner.refresh_from_db()

        return result

    def test_previously_notified_winner_receives_correction(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.disqualify(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).count(),
            1,
        )

    def test_unnotified_winner_does_not_receive_correction(self):

        winner = self.make_winner()

        self.disqualify(winner)

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).exists(),
        )

    def test_publication_without_notification_does_not_create_correction(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        self.disqualify(winner)

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).exists(),
        )

    def test_original_winner_notification_is_preserved(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        original_notification = self.notifications(
            winner,
            "contest_winner",
        ).get()

        self.disqualify(winner)

        self.assertTrue(
            Notification.objects.filter(
                pk=original_notification.pk,
            ).exists(),
        )

    def test_corrective_notification_has_correct_key(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.disqualify(winner)

        notification = self.notifications(
            winner,
            "contest_winner_disqualified",
        ).get()

        self.assertEqual(
            notification.deduplication_key,
            (
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:disqualified"
            ),
        )

    def test_corrective_notification_has_correct_link(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.disqualify(winner)

        notification = self.notifications(
            winner,
            "contest_winner_disqualified",
        ).get()

        self.assertEqual(
            notification.link,
            "/my-participations",
        )

    def test_repeated_disqualification_does_not_duplicate_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.disqualify(winner)

        self.disqualify(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).count(),
            1,
        )

    def test_inactive_user_does_not_receive_correction(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.disqualify(winner)

        self.assertEqual(
            winner.status,
            Status.DISQUALIFIED,
        )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).exists(),
        )

    def test_reactivated_user_can_receive_missing_correction(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        user = winner.participation.user

        user.is_active = False

        user.save(
            update_fields=["is_active"],
        )

        self.disqualify(winner)

        user.is_active = True

        user.save(
            update_fields=["is_active"],
        )

        send_winner_disqualification_notification(
            winner_id=winner.pk,
        )

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).count(),
            1,
        )

    def test_repeated_disqualification_repairs_missing_correction(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        self.disqualify(winner)

        # Simulate missing historical notification.

        self.notifications(
            winner,
            "contest_winner_disqualified",
        ).delete()

        original_notes = winner.notes

        self.disqualify(winner)

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).count(),
            1,
        )

        self.assertEqual(
            winner.notes,
            original_notes,
        )

    def test_non_disqualified_winner_does_not_receive_correction(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        send_winner_disqualification_notification(
            winner_id=winner.pk,
        )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).exists(),
        )

    def test_correction_failure_rolls_back_disqualification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        original_notes = winner.notes

        original_timestamp = winner.published_at

        with patch(
            "contests.services.winners."
            "notify_contest_winner_disqualified",
            side_effect=RuntimeError(
                "Corrective notification failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.disqualify(winner)

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.CONFIRMED,
        )

        self.assertTrue(winner.is_published)

        self.assertEqual(
            winner.published_at,
            original_timestamp,
        )

        self.assertEqual(
            winner.notes,
            original_notes,
        )

        self.assertFalse(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).exists(),
        )

    def test_disqualification_can_be_retried_after_rollback(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        self.publish(winner)

        with patch(
            "contests.services.winners."
            "notify_contest_winner_disqualified",
            side_effect=RuntimeError(
                "Temporary failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.disqualify(winner)

        self.disqualify(winner)

        self.assertEqual(
            winner.status,
            Status.DISQUALIFIED,
        )

        self.assertEqual(
            self.notifications(
                winner,
                "contest_winner_disqualified",
            ).count(),
            1,
        )


# =========================================================
# TRANSACTION ROLLBACK TESTS
# =========================================================

class WinnerRollbackTests(WinnerTestCase):

    def test_status_save_failure_preserves_original_state(self):

        winner = self.make_winner()

        original_notes = winner.notes

        with patch(
            "contests.services.winners.Winner.save",
            side_effect=RuntimeError(
                "Winner storage failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                mark_winner_contacted(
                    winner_id=winner.pk,
                    operator=self.admin,
                )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.SELECTED,
        )

        self.assertEqual(
            winner.notes,
            original_notes,
        )

    def test_publication_failure_does_not_schedule_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
        )

        with self.captureOnCommitCallbacks(
            execute=True,
        ) as callbacks:

            with patch(
                "contests.services.winners.Winner.save",
                side_effect=RuntimeError(
                    "Publication storage failure.",
                ),
            ):

                with self.assertRaises(RuntimeError):

                    publish_winner(
                        winner_id=winner.pk,
                        operator=self.admin,
                    )

        winner.refresh_from_db()

        self.assertFalse(winner.is_published)

        self.assertIsNone(winner.published_at)

        self.assertEqual(len(callbacks), 0)

    def test_delivery_failure_does_not_schedule_notification(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        with self.captureOnCommitCallbacks(
            execute=True,
        ) as callbacks:

            with patch(
                "contests.services.winners.Winner.save",
                side_effect=RuntimeError(
                    "Delivery storage failure.",
                ),
            ):

                with self.assertRaises(RuntimeError):

                    mark_winner_delivered(
                        winner_id=winner.pk,
                        operator=self.admin,
                    )

        winner.refresh_from_db()

        self.assertEqual(
            winner.status,
            Status.CONFIRMED,
        )

        self.assertIsNone(winner.delivered_at)

        self.assertEqual(len(callbacks), 0)

    def test_unpublication_failure_preserves_publication(self):

        winner = self.make_winner(
            status=Status.CONFIRMED,
            published=True,
        )

        original_timestamp = winner.published_at

        with patch(
            "contests.services.winners.Winner.save",
            side_effect=RuntimeError(
                "Unpublication storage failure.",
            ),
        ):

            with self.assertRaises(RuntimeError):

                unpublish_winner(
                    winner_id=winner.pk,
                    operator=self.admin,
                    reason="Correction.",
                )

        winner.refresh_from_db()

        self.assertTrue(winner.is_published)

        self.assertEqual(
            winner.published_at,
            original_timestamp,
        )


# =========================================================
# WINNER TIMESTAMP REGRESSION TESTS
# =========================================================

class WinnerTimestampTests(WinnerTestCase):

    def invalid_timestamps(self):
        return (
            None,
            self.contest.ends_at - timedelta(seconds=1),
            timezone.now() + timedelta(days=1),
        )

    def assert_rejected_without_changes(self, winner, operation, code):
        fields = ("status", "is_published", "published_at", "delivered_at", "notes")
        before = Winner.objects.filter(pk=winner.pk).values(*fields).get()

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            self.assert_error(
                code, operation, winner_id=winner.pk, operator=self.admin,
            )

        self.assertEqual(len(callbacks), 0)
        self.assertEqual(
            Winner.objects.filter(pk=winner.pk).values(*fields).get(), before,
        )
        self.assert_no_winner_notifications(winner)

    def assert_no_winner_notifications(self, winner):
        for kind in ("contest_winner", "contest_prize_delivered"):
            self.assertFalse(self.notifications(winner, kind).exists())

    def test_repeated_publication_rejects_invalid_timestamp(self):
        for timestamp in self.invalid_timestamps():
            with self.subTest(timestamp=timestamp):
                winner = self.make_winner(
                    status=Status.CONFIRMED, published=True, published_at=timestamp,
                )
                self.assert_rejected_without_changes(
                    winner, publish_winner, "invalid_publication_timestamp",
                )

    def test_publication_rejects_invalid_existing_delivery(self):
        for timestamp in self.invalid_timestamps():
            with self.subTest(timestamp=timestamp):
                winner = self.make_winner(status=Status.DELIVERED, delivered_at=timestamp)
                self.assert_rejected_without_changes(
                    winner, publish_winner, "invalid_delivery_timestamp",
                )

    def test_repeated_delivery_rejects_invalid_timestamp(self):
        for timestamp in self.invalid_timestamps():
            with self.subTest(timestamp=timestamp):
                winner = self.make_winner(
                    status=Status.DELIVERED, published=True, delivered_at=timestamp,
                )
                self.assert_rejected_without_changes(
                    winner, mark_winner_delivered, "invalid_delivery_timestamp",
                )

    def test_delivery_rejects_invalid_publication_timestamp(self):
        for timestamp in self.invalid_timestamps():
            with self.subTest(timestamp=timestamp):
                winner = self.make_winner(
                    status=Status.CONFIRMED, published=True, published_at=timestamp,
                )
                self.assert_rejected_without_changes(
                    winner, mark_winner_delivered, "invalid_publication_timestamp",
                )

    def test_callbacks_reject_invalid_publication_timestamp(self):
        for timestamp in self.invalid_timestamps():
            with self.subTest(timestamp=timestamp):
                winner = self.make_winner(
                    status=Status.DELIVERED, published=True, published_at=timestamp,
                )
                with self.assertLogs(
                    "contests.services.winners", level="ERROR",
                ) as publication_logs:
                    send_winner_publication_notification(winner_id=winner.pk)

                with self.assertLogs(
                    "contests.services.winners", level="ERROR",
                ) as delivery_logs:
                    send_prize_delivery_notification(winner_id=winner.pk)

                for logs in (publication_logs, delivery_logs):
                    self.assertEqual(len(logs.records), 1)
                    exception = logs.records[0].exc_info
                    self.assertIsNotNone(exception)
                    self.assertIsInstance(exception[1], ValidationError)
                    self.assertIn(
                        "Invalid winner publication timestamp.",
                        exception[1].messages,
                    )

                self.assert_no_winner_notifications(winner)

    def test_callbacks_reject_invalid_delivery_timestamp(self):
        for timestamp in self.invalid_timestamps():
            with self.subTest(timestamp=timestamp):
                winner = self.make_winner(
                    status=Status.DELIVERED, published=True, delivered_at=timestamp,
                )
                with self.assertLogs(
                    "contests.services.winners", level="ERROR",
                ) as publication_logs:
                    send_winner_publication_notification(winner_id=winner.pk)

                with self.assertLogs(
                    "contests.services.winners", level="ERROR",
                ) as delivery_logs:
                    send_prize_delivery_notification(winner_id=winner.pk)

                for logs in (publication_logs, delivery_logs):
                    self.assertEqual(len(logs.records), 1)
                    exception = logs.records[0].exc_info
                    self.assertIsNotNone(exception)
                    self.assertIsInstance(exception[1], ValidationError)
                    self.assertIn(
                        "Invalid prize delivery timestamp.",
                        exception[1].messages,
                    )

                self.assert_no_winner_notifications(winner)

    def test_publication_at_contest_end_is_valid(self):
        winner = self.make_winner(
            status=Status.CONFIRMED, published=True, published_at=self.contest.ends_at,
        )
        self.publish(winner)
        self.assertEqual(winner.published_at, self.contest.ends_at)
        self.assertEqual(self.notifications(winner, "contest_winner").count(), 1)

    def test_delivery_at_contest_end_before_publication_is_valid(self):
        winner = self.make_winner(
            status=Status.DELIVERED, delivered_at=self.contest.ends_at,
        )
        self.publish(winner)
        self.assertEqual(winner.delivered_at, self.contest.ends_at)
        self.assertLess(winner.delivered_at, winner.published_at)
        self.assertEqual(self.notifications(winner, "contest_winner").count(), 1)
        self.assertEqual(self.notifications(winner, "contest_prize_delivered").count(), 1)
