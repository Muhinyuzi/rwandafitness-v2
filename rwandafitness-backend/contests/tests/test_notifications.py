from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.utils import timezone

from contests.models import (
    Contest,
    Participation,
    Winner,
)

from contests.services.notifications import (
    get_contest_link,
    get_contest_winners_link,
    validate_saved_instance,
    validate_contest_ended,
    validate_participation,
    validate_winner,
    validate_published_winner,
    validate_finalized_results,
    notify_contest_participation,
    notify_contest_closed,
    notify_contest_canceled,
    notify_contest_winner,
    notify_contest_results,
    notify_contest_prize_delivered,
    notify_contest_winner_disqualified,
)

from contests.services.cancellation import cancel_contest

from notifications.models import Notification

from .factories import (
    create_user,
    create_admin,
    create_contest,
    create_open_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_finalized_contest,
    create_prize,
    create_draw,
    create_winner,
    create_participation,
    create_eligible_participation,
    create_ineligible_participation,
)


Status = Winner.Status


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
class ContestNotificationTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.contest = create_completed_contest()

        cls.user = create_user()

        cls.participation = create_eligible_participation(
            contest=cls.contest,
            user=cls.user,
        )

        cls.prize = create_prize(
            contest=cls.contest,
        )

        cls.draw = create_draw(
            contest=cls.contest,
        )

    def make_winner(
        self,
        status=Status.CONFIRMED,
        published=True,
        **overrides,
    ):

        defaults = {
            "draw": self.draw,
            "participation": self.participation,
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

    def make_finalized_participation(
        self,
        **overrides,
    ):

        contest = create_finalized_contest()

        defaults = {
            "contest": contest,
            "user": self.user,
        }

        defaults.update(overrides)

        return create_eligible_participation(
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

    def assert_notification(
        self,
        result,
        *,
        user,
        notification_type,
        title,
        link,
        key,
        created=True,
    ):

        notification, was_created = result

        self.assertIsNotNone(notification)

        self.assertEqual(
            was_created,
            created,
        )

        notification.refresh_from_db()

        self.assertEqual(
            notification.user_id,
            user.pk,
        )

        self.assertEqual(
            notification.notification_type,
            notification_type,
        )

        self.assertEqual(
            notification.title,
            title,
        )

        self.assertEqual(
            notification.link,
            link,
        )

        self.assertEqual(
            notification.deduplication_key,
            key,
        )

        self.assertTrue(
            notification.message,
        )

        return notification

    def assert_no_notifications(self):

        self.assertFalse(
            Notification.objects.exists(),
        )

    def deactivate_user(self):

        self.user.is_active = False

        self.user.save(
            update_fields=["is_active"],
        )

    def disqualify_record(self, winner):

        # Direct database update for notification-service
        # tests. The winner lifecycle is tested separately.

        winner.status = Status.DISQUALIFIED

        winner.is_published = False

        winner.published_at = None

        winner.save(
            update_fields=[
                "status",
                "is_published",
                "published_at",
            ],
        )

        return winner


# =========================================================
# HELPER VALIDATION
# =========================================================

class NotificationHelperTests(
    ContestNotificationTestCase,
):

    def test_contest_link(self):

        self.assertEqual(
            get_contest_link(self.contest),
            f"/contests/{self.contest.slug}",
        )

    def test_contest_winners_link(self):

        self.assertEqual(
            get_contest_winners_link(self.contest),
            f"/contests/{self.contest.slug}/winners",
        )

    def test_saved_instance_is_accepted(self):

        self.assertIsNone(
            validate_saved_instance(
                self.participation,
            ),
        )

    def test_none_instance_is_rejected(self):

        self.assert_error(
            "invalid_instance",
            validate_saved_instance,
            instance=None,
        )

    def test_unsaved_instance_is_rejected(self):

        self.assert_error(
            "invalid_instance",
            validate_saved_instance,
            instance=Participation(),
        )

    def test_unsaved_instance_with_pk_is_rejected(self):

        instance = Participation(pk=999999)

        self.assert_error(
            "invalid_instance",
            validate_saved_instance,
            instance=instance,
        )

    def test_ended_contest_is_accepted(self):

        self.assertIsNone(
            validate_contest_ended(
                self.contest,
            ),
        )

    def test_open_contest_has_not_ended(self):

        self.assert_error(
            "contest_not_ended",
            validate_contest_ended,
            contest=create_open_contest(),
        )

    def test_participation_requires_rules_acceptance(self):

        participation = create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        self.assert_error(
            "rules_not_accepted",
            validate_participation,
            participation=participation,
        )

    def test_ineligible_participation_is_valid(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        self.assertIsNone(
            validate_participation(
                participation,
            ),
        )


# =========================================================
# PARTICIPATION NOTIFICATIONS
# =========================================================

class ParticipationNotificationTests(
    ContestNotificationTestCase,
):

    def test_participation_notification_is_created(self):

        result = notify_contest_participation(
            participation=self.participation,
        )

        notification = self.assert_notification(
            result,
            user=self.user,
            notification_type="contest_participation",
            title="Participation successful!",
            link="/my-participations",
            key=(
                f"contest:{self.contest.pk}:"
                f"participation:{self.participation.pk}"
            ),
        )

        self.assertIn(
            self.contest.title,
            notification.message,
        )

        self.assertFalse(
            notification.is_read,
        )

        self.assertIsNone(
            notification.read_at,
        )

    def test_open_contest_participation_is_notified(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
            user=self.user,
        )

        notification, created = (
            notify_contest_participation(
                participation=participation,
            )
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.user_id,
            self.user.pk,
        )

    def test_ineligible_participant_is_notified(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        notification, created = (
            notify_contest_participation(
                participation=participation,
            )
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.user_id,
            participation.user_id,
        )

    def test_inactive_user_is_skipped(self):

        self.deactivate_user()

        result = notify_contest_participation(
            participation=self.participation,
        )

        self.assertEqual(
            result,
            (None, False),
        )

        self.assert_no_notifications()

    def test_unsaved_participation_is_rejected(self):

        self.assert_error(
            "invalid_instance",
            notify_contest_participation,
            participation=Participation(),
        )

        self.assert_no_notifications()

    def test_rules_not_accepted_is_rejected(self):

        participation = create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        self.assert_error(
            "rules_not_accepted",
            notify_contest_participation,
            participation=participation,
        )

        self.assert_no_notifications()

    def test_repeated_notification_is_idempotent(self):

        first, first_created = (
            notify_contest_participation(
                participation=self.participation,
            )
        )

        second, second_created = (
            notify_contest_participation(
                participation=self.participation,
            )
        )

        self.assertTrue(first_created)

        self.assertFalse(second_created)

        self.assertEqual(
            first.pk,
            second.pk,
        )

        self.assertEqual(
            Notification.objects.count(),
            1,
        )

    def test_retry_preserves_read_status(self):

        notification, _ = (
            notify_contest_participation(
                participation=self.participation,
            )
        )

        notification.is_read = True

        notification.read_at = timezone.now()

        notification.save(
            update_fields=[
                "is_read",
                "read_at",
            ],
        )

        original_read_at = notification.read_at

        repeated, created = (
            notify_contest_participation(
                participation=self.participation,
            )
        )

        self.assertFalse(created)

        self.assertTrue(repeated.is_read)

        self.assertEqual(
            repeated.read_at,
            original_read_at,
        )

    def test_different_participations_have_distinct_keys(self):

        second_participation = (
            create_eligible_participation(
                contest=self.contest,
            )
        )

        first, _ = notify_contest_participation(
            participation=self.participation,
        )

        second, _ = notify_contest_participation(
            participation=second_participation,
        )

        self.assertNotEqual(
            first.deduplication_key,
            second.deduplication_key,
        )

        self.assertEqual(
            Notification.objects.count(),
            2,
        )


# =========================================================
# CONTEST CLOSURE NOTIFICATIONS
# =========================================================

class ClosureNotificationTests(
    ContestNotificationTestCase,
):

    def test_completed_contest_notification(self):

        result = notify_contest_closed(
            participation=self.participation,
        )

        notification = self.assert_notification(
            result,
            user=self.user,
            notification_type="contest_closed",
            title="The contest has ended",
            link="/my-participations",
            key=(
                f"contest:{self.contest.pk}:"
                f"closed:user:{self.user.pk}"
            ),
        )

        self.assertIn(
            self.contest.title,
            notification.message,
        )

    def test_closed_contest_notification(self):

        participation = create_eligible_participation(
            contest=create_closed_contest(),
        )

        notification, created = (
            notify_contest_closed(
                participation=participation,
            )
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.notification_type,
            "contest_closed",
        )

    def test_open_contest_is_rejected(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
        )

        self.assert_error(
            "contest_not_ended",
            notify_contest_closed,
            participation=participation,
        )

        self.assert_no_notifications()

    def test_expired_published_contest_is_rejected(self):

        participation = create_eligible_participation(
            contest=create_expired_contest(),
        )

        self.assert_error(
            "contest_not_closed",
            notify_contest_closed,
            participation=participation,
        )

        self.assert_no_notifications()

    def test_canceled_contest_is_rejected(self):

        contest = create_expired_contest(
            status=Contest.Status.CANCELED,
        )

        participation = create_eligible_participation(
            contest=contest,
        )

        self.assert_error(
            "contest_not_closed",
            notify_contest_closed,
            participation=participation,
        )

    def test_ineligible_participant_is_notified(self):

        participation = create_ineligible_participation(
            contest=self.contest,
        )

        notification, created = (
            notify_contest_closed(
                participation=participation,
            )
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.user_id,
            participation.user_id,
        )

    def test_inactive_user_is_skipped(self):

        self.deactivate_user()

        self.assertEqual(
            notify_contest_closed(
                participation=self.participation,
            ),
            (None, False),
        )

        self.assert_no_notifications()

    def test_rules_not_accepted_is_rejected(self):

        participation = create_participation(
            contest=self.contest,
            accepted_rules=False,
            is_eligible=False,
        )

        self.assert_error(
            "rules_not_accepted",
            notify_contest_closed,
            participation=participation,
        )

    def test_closure_notification_is_idempotent(self):

        first, first_created = notify_contest_closed(
            participation=self.participation,
        )

        second, second_created = notify_contest_closed(
            participation=self.participation,
        )

        self.assertTrue(first_created)

        self.assertFalse(second_created)

        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            Notification.objects.count(),
            1,
        )


# =========================================================
# WINNER VALIDATION
# =========================================================

class WinnerNotificationValidationTests(
    ContestNotificationTestCase,
):

    def test_valid_winner_is_accepted(self):

        winner = self.make_winner()

        self.assertIsNone(
            validate_winner(winner),
        )

    def test_unsaved_winner_is_rejected(self):

        self.assert_error(
            "invalid_instance",
            validate_winner,
            winner=Winner(),
        )

    def test_ineligible_winner_is_rejected(self):

        winner = self.make_winner()

        self.participation.is_eligible = False

        self.participation.save(
            update_fields=["is_eligible"],
        )

        self.assert_error(
            "winner_not_eligible",
            validate_winner,
            winner=winner,
        )

    def test_rules_not_accepted_is_rejected(self):

        winner = self.make_winner()

        self.participation.is_eligible = False

        self.participation.accepted_rules = False

        self.participation.save(
            update_fields=[
                "is_eligible",
                "accepted_rules",
            ],
        )

        self.assert_error(
            "rules_not_accepted",
            validate_winner,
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
            "invalid_winner_contest",
            validate_winner,
            winner=winner,
        )

    def test_foreign_prize_is_rejected(self):

        winner = self.make_winner()

        winner.prize = create_prize(
            contest=create_completed_contest(),
        )

        self.assert_error(
            "invalid_winner_contest",
            validate_winner,
            winner=winner,
        )

    def test_non_completed_contest_is_rejected(self):

        winner = self.make_winner()

        self.contest.status = Contest.Status.CLOSED

        self.contest.save(
            update_fields=["status"],
        )

        self.assert_error(
            "contest_not_completed",
            validate_winner,
            winner=winner,
        )

    def test_contest_must_have_ended(self):

        winner = self.make_winner()

        self.contest.ends_at = (
            timezone.now()
            + timedelta(days=1)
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
            validate_winner,
            winner=winner,
        )


# =========================================================
# WINNER PUBLICATION NOTIFICATIONS
# =========================================================

class WinnerPublicationNotificationTests(
    ContestNotificationTestCase,
):

    def test_confirmed_published_winner_is_notified(self):

        winner = self.make_winner()

        result = notify_contest_winner(
            winner=winner,
        )

        notification = self.assert_notification(
            result,
            user=self.user,
            notification_type="contest_winner",
            title="Congratulations! You won!",
            link="/my-participations",
            key=(
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:published"
            ),
        )

        self.assertIn(
            self.prize.name,
            notification.message,
        )

        self.assertIn(
            self.contest.title,
            notification.message,
        )

    def test_delivered_published_winner_is_notified(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        notification, created = notify_contest_winner(
            winner=winner,
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.notification_type,
            "contest_winner",
        )

    def test_selected_winner_is_not_notified(self):

        winner = self.make_winner(
            status=Status.SELECTED,
            published=False,
        )

        self.assert_error(
            "winner_not_confirmed",
            notify_contest_winner,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_contacted_winner_is_not_notified(self):

        winner = self.make_winner(
            status=Status.CONTACTED,
            published=False,
        )

        self.assert_error(
            "winner_not_confirmed",
            notify_contest_winner,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_disqualified_winner_is_not_notified(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        self.assert_error(
            "winner_not_confirmed",
            notify_contest_winner,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_unpublished_winner_is_not_notified(self):

        winner = self.make_winner(
            published=False,
        )

        self.assert_error(
            "winner_not_published",
            notify_contest_winner,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_missing_publication_date_is_rejected(self):

        winner = self.make_winner(
            published_at=None,
        )

        self.assert_error(
            "winner_not_published",
            notify_contest_winner,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_future_publication_date_is_rejected(self):

        winner = self.make_winner(
            published_at=(
                timezone.now()
                + timedelta(days=1)
            ),
        )

        self.assert_error(
            "winner_not_published",
            notify_contest_winner,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_inactive_winner_is_skipped(self):

        winner = self.make_winner()

        self.deactivate_user()

        self.assertEqual(
            notify_contest_winner(
                winner=winner,
            ),
            (None, False),
        )

        self.assert_no_notifications()

    def test_winner_notification_is_idempotent(self):

        winner = self.make_winner()

        first, first_created = notify_contest_winner(
            winner=winner,
        )

        second, second_created = notify_contest_winner(
            winner=winner,
        )

        self.assertTrue(first_created)

        self.assertFalse(second_created)

        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            Notification.objects.count(),
            1,
        )

    def test_republication_does_not_duplicate_notification(self):

        winner = self.make_winner()

        first, _ = notify_contest_winner(
            winner=winner,
        )

        winner.is_published = False

        winner.published_at = None

        winner.save(
            update_fields=[
                "is_published",
                "published_at",
            ],
        )

        winner.is_published = True

        winner.published_at = timezone.now()

        winner.save(
            update_fields=[
                "is_published",
                "published_at",
            ],
        )

        second, created = notify_contest_winner(
            winner=winner,
        )

        self.assertFalse(created)

        self.assertEqual(first.pk, second.pk)


# =========================================================
# OFFICIAL RESULTS NOTIFICATIONS
# =========================================================

class ResultsNotificationTests(
    ContestNotificationTestCase,
):

    def test_finalized_results_notification_is_created(self):

        participation = (
            self.make_finalized_participation()
        )

        contest = participation.contest

        result = notify_contest_results(
            participation=participation,
        )

        notification = self.assert_notification(
            result,
            user=self.user,
            notification_type="contest_results",
            title="Contest results are available",
            link=f"/contests/{contest.slug}/winners",
            key=(
                f"contest:{contest.pk}:"
                f"results:user:{self.user.pk}"
            ),
        )

        self.assertIn(
            contest.title,
            notification.message,
        )

    def test_unfinalized_results_are_rejected(self):

        self.assert_error(
            "results_not_finalized",
            notify_contest_results,
            participation=self.participation,
        )

        self.assert_no_notifications()

    def test_future_finalization_is_rejected(self):

        participation = (
            self.make_finalized_participation()
        )

        contest = participation.contest

        contest.results_finalized_at = (
            timezone.now()
            + timedelta(days=1)
        )

        contest.save(
            update_fields=[
                "results_finalized_at",
            ],
        )

        self.assert_error(
            "results_not_finalized",
            notify_contest_results,
            participation=participation,
        )

        self.assert_no_notifications()

    def test_open_contest_results_are_rejected(self):

        participation = create_eligible_participation(
            contest=create_open_contest(),
        )

        self.assert_error(
            "contest_not_ended",
            notify_contest_results,
            participation=participation,
        )

        self.assert_no_notifications()

    def test_closed_contest_results_are_rejected(self):

        participation = create_eligible_participation(
            contest=create_closed_contest(),
        )

        self.assert_error(
            "contest_not_completed",
            notify_contest_results,
            participation=participation,
        )

        self.assert_no_notifications()

    def test_ineligible_participant_receives_results(self):

        participation = create_ineligible_participation(
            contest=create_finalized_contest(),
        )

        notification, created = notify_contest_results(
            participation=participation,
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.user_id,
            participation.user_id,
        )

    def test_inactive_participant_is_skipped(self):

        participation = (
            self.make_finalized_participation()
        )

        self.deactivate_user()

        self.assertEqual(
            notify_contest_results(
                participation=participation,
            ),
            (None, False),
        )

        self.assert_no_notifications()

    def test_rules_not_accepted_is_rejected(self):

        participation = create_participation(
            contest=create_finalized_contest(),
            accepted_rules=False,
            is_eligible=False,
        )

        self.assert_error(
            "rules_not_accepted",
            notify_contest_results,
            participation=participation,
        )

    def test_results_notification_is_idempotent(self):

        participation = (
            self.make_finalized_participation()
        )

        first, first_created = notify_contest_results(
            participation=participation,
        )

        second, second_created = notify_contest_results(
            participation=participation,
        )

        self.assertTrue(first_created)

        self.assertFalse(second_created)

        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            Notification.objects.count(),
            1,
        )


# =========================================================
# PRIZE DELIVERY NOTIFICATIONS
# =========================================================

class PrizeDeliveryNotificationTests(
    ContestNotificationTestCase,
):

    def test_delivered_prize_notification_is_created(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        result = notify_contest_prize_delivered(
            winner=winner,
        )

        notification = self.assert_notification(
            result,
            user=self.user,
            notification_type="contest_prize_delivered",
            title="Your prize has been delivered!",
            link="/my-participations",
            key=(
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:delivered"
            ),
        )

        self.assertIn(
            self.prize.name,
            notification.message,
        )

    def test_confirmed_winner_has_no_delivery_notification(self):

        winner = self.make_winner()

        self.assert_error(
            "prize_not_delivered",
            notify_contest_prize_delivered,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_unpublished_delivery_is_not_disclosed(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
            published=False,
        )

        self.assert_error(
            "winner_not_published",
            notify_contest_prize_delivered,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_missing_delivery_date_is_rejected(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
            delivered_at=None,
        )

        self.assert_error(
            "invalid_delivery_date",
            notify_contest_prize_delivered,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_future_delivery_date_is_rejected(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
            delivered_at=(
                timezone.now()
                + timedelta(days=1)
            ),
        )

        self.assert_error(
            "invalid_delivery_date",
            notify_contest_prize_delivered,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_inactive_recipient_is_skipped(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        self.deactivate_user()

        self.assertEqual(
            notify_contest_prize_delivered(
                winner=winner,
            ),
            (None, False),
        )

        self.assert_no_notifications()

    def test_delivery_notification_is_idempotent(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        first, first_created = (
            notify_contest_prize_delivered(
                winner=winner,
            )
        )

        second, second_created = (
            notify_contest_prize_delivered(
                winner=winner,
            )
        )

        self.assertTrue(first_created)

        self.assertFalse(second_created)

        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            Notification.objects.count(),
            1,
        )

    def test_publication_and_delivery_have_distinct_keys(self):

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        publication, _ = notify_contest_winner(
            winner=winner,
        )

        delivery, _ = notify_contest_prize_delivered(
            winner=winner,
        )

        self.assertNotEqual(
            publication.pk,
            delivery.pk,
        )

        self.assertNotEqual(
            publication.deduplication_key,
            delivery.deduplication_key,
        )

        self.assertEqual(
            Notification.objects.count(),
            2,
        )


# =========================================================
# DISQUALIFICATION NOTIFICATIONS
# =========================================================

class DisqualificationNotificationTests(
    ContestNotificationTestCase,
):

    def make_previously_notified_winner(self):

        winner = self.make_winner()

        original, _ = notify_contest_winner(
            winner=winner,
        )

        return winner, original

    def test_corrective_notification_is_created(self):

        winner, original = (
            self.make_previously_notified_winner()
        )

        self.disqualify_record(winner)

        result = notify_contest_winner_disqualified(
            winner=winner,
        )

        corrective = self.assert_notification(
            result,
            user=self.user,
            notification_type=(
                "contest_winner_disqualified"
            ),
            title="Contest winner status updated",
            link="/my-participations",
            key=(
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:disqualified"
            ),
        )

        self.assertNotEqual(
            original.pk,
            corrective.pk,
        )

        self.assertIn(
            self.contest.title,
            corrective.message,
        )

        self.assertEqual(
            Notification.objects.count(),
            2,
        )

    def test_original_notification_is_preserved(self):

        winner, original = (
            self.make_previously_notified_winner()
        )

        original_key = original.deduplication_key

        original_message = original.message

        original_title = original.title

        original_created_at = original.created_at

        self.disqualify_record(winner)

        notify_contest_winner_disqualified(
            winner=winner,
        )

        original.refresh_from_db()

        self.assertEqual(
            original.deduplication_key,
            original_key,
        )

        self.assertEqual(
            original.message,
            original_message,
        )

        self.assertEqual(
            original.title,
            original_title,
        )

        self.assertEqual(
            original.created_at,
            original_created_at,
        )

        self.assertEqual(
            original.notification_type,
            "contest_winner",
        )

    def test_original_read_status_is_preserved(self):

        winner, original = (
            self.make_previously_notified_winner()
        )

        original.is_read = True

        original.read_at = timezone.now()

        original.save(
            update_fields=[
                "is_read",
                "read_at",
            ],
        )

        original_read_at = original.read_at

        self.disqualify_record(winner)

        notify_contest_winner_disqualified(
            winner=winner,
        )

        original.refresh_from_db()

        self.assertTrue(original.is_read)

        self.assertEqual(
            original.read_at,
            original_read_at,
        )

    def test_never_notified_winner_is_skipped(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        result = notify_contest_winner_disqualified(
            winner=winner,
        )

        self.assertEqual(
            result,
            (None, False),
        )

        self.assert_no_notifications()

    def test_published_but_never_notified_winner_is_skipped(self):

        winner = self.make_winner()

        self.disqualify_record(winner)

        self.assertEqual(
            notify_contest_winner_disqualified(
                winner=winner,
            ),
            (None, False),
        )

        self.assert_no_notifications()

    def test_non_disqualified_winner_is_rejected(self):

        winner = self.make_winner()

        self.assert_error(
            "winner_not_disqualified",
            notify_contest_winner_disqualified,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_disqualified_published_winner_is_rejected(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=True,
        )

        self.assert_error(
            "winner_still_published",
            notify_contest_winner_disqualified,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_remaining_publication_date_is_rejected(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
            published_at=timezone.now(),
        )

        self.assert_error(
            "winner_still_published",
            notify_contest_winner_disqualified,
            winner=winner,
        )

    def test_delivered_prize_cannot_be_disqualified(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
            delivered_at=timezone.now(),
        )

        self.assert_error(
            "prize_already_delivered",
            notify_contest_winner_disqualified,
            winner=winner,
        )

        self.assert_no_notifications()

    def test_inactive_user_is_skipped(self):

        winner, original = (
            self.make_previously_notified_winner()
        )

        self.disqualify_record(winner)

        self.deactivate_user()

        result = notify_contest_winner_disqualified(
            winner=winner,
        )

        self.assertEqual(
            result,
            (None, False),
        )

        self.assertEqual(
            Notification.objects.count(),
            1,
        )

        self.assertTrue(
            Notification.objects.filter(
                pk=original.pk,
            ).exists(),
        )

    def test_reactivated_user_can_receive_correction(self):

        winner, _ = (
            self.make_previously_notified_winner()
        )

        self.disqualify_record(winner)

        self.deactivate_user()

        self.assertEqual(
            notify_contest_winner_disqualified(
                winner=winner,
            ),
            (None, False),
        )

        self.user.is_active = True

        self.user.save(
            update_fields=["is_active"],
        )

        notification, created = (
            notify_contest_winner_disqualified(
                winner=winner,
            )
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.user_id,
            self.user.pk,
        )

    def test_ineligible_winner_can_receive_correction(self):

        winner, _ = (
            self.make_previously_notified_winner()
        )

        self.disqualify_record(winner)

        self.participation.is_eligible = False

        self.participation.save(
            update_fields=["is_eligible"],
        )

        notification, created = (
            notify_contest_winner_disqualified(
                winner=winner,
            )
        )

        self.assertTrue(created)

        self.assertEqual(
            notification.notification_type,
            "contest_winner_disqualified",
        )

    def test_rules_acceptance_loss_does_not_block_correction(self):

        winner, _ = (
            self.make_previously_notified_winner()
        )

        self.disqualify_record(winner)

        self.participation.is_eligible = False

        self.participation.accepted_rules = False

        self.participation.save(
            update_fields=[
                "is_eligible",
                "accepted_rules",
            ],
        )

        notification, created = (
            notify_contest_winner_disqualified(
                winner=winner,
            )
        )

        self.assertTrue(created)

        self.assertIsNotNone(notification)

    def test_foreign_participation_is_rejected(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        winner.participation = (
            create_eligible_participation(
                contest=create_completed_contest(),
            )
        )

        self.assert_error(
            "invalid_winner_contest",
            notify_contest_winner_disqualified,
            winner=winner,
        )

    def test_foreign_prize_is_rejected(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        winner.prize = create_prize(
            contest=create_completed_contest(),
        )

        self.assert_error(
            "invalid_winner_contest",
            notify_contest_winner_disqualified,
            winner=winner,
        )

    def test_non_completed_contest_is_rejected(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        self.contest.status = Contest.Status.CLOSED

        self.contest.save(
            update_fields=["status"],
        )

        self.assert_error(
            "contest_not_completed",
            notify_contest_winner_disqualified,
            winner=winner,
        )

    def test_original_notification_must_belong_to_recipient(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        Notification.objects.create(
            user=create_user(),
            notification_type="contest_winner",
            title="Original notification",
            deduplication_key=(
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:published"
            ),
        )

        self.assertEqual(
            notify_contest_winner_disqualified(
                winner=winner,
            ),
            (None, False),
        )

        self.assertFalse(
            Notification.objects.filter(
                notification_type=(
                    "contest_winner_disqualified"
                ),
            ).exists(),
        )

    def test_original_notification_must_have_correct_type(self):

        winner = self.make_winner(
            status=Status.DISQUALIFIED,
            published=False,
        )

        Notification.objects.create(
            user=self.user,
            notification_type="system",
            title="Incorrect notification type",
            deduplication_key=(
                f"contest:{self.contest.pk}:"
                f"winner:{winner.pk}:published"
            ),
        )

        self.assertEqual(
            notify_contest_winner_disqualified(
                winner=winner,
            ),
            (None, False),
        )

    def test_corrective_notification_is_idempotent(self):

        winner, _ = (
            self.make_previously_notified_winner()
        )

        self.disqualify_record(winner)

        first, first_created = (
            notify_contest_winner_disqualified(
                winner=winner,
            )
        )

        second, second_created = (
            notify_contest_winner_disqualified(
                winner=winner,
            )
        )

        self.assertTrue(first_created)

        self.assertFalse(second_created)

        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            Notification.objects.count(),
            2,
        )

    def test_unsaved_winner_is_rejected(self):

        self.assert_error(
            "invalid_instance",
            notify_contest_winner_disqualified,
            winner=Winner(),
        )

        self.assert_no_notifications()


# =========================================================
# NOTIFICATION KEY ISOLATION
# =========================================================

class NotificationKeyIsolationTests(
    ContestNotificationTestCase,
):

    def test_all_standard_notification_keys_are_distinct(self):

        self.contest.results_finalized_at = (
            timezone.now()
        )

        self.contest.save(
            update_fields=[
                "results_finalized_at",
            ],
        )

        winner = self.make_winner(
            status=Status.DELIVERED,
        )

        results = [
            notify_contest_participation(
                participation=self.participation,
            ),
            notify_contest_closed(
                participation=self.participation,
            ),
            notify_contest_winner(
                winner=winner,
            ),
            notify_contest_results(
                participation=self.participation,
            ),
            notify_contest_prize_delivered(
                winner=winner,
            ),
        ]

        keys = {
            notification.deduplication_key
            for notification, _ in results
        }

        self.assertEqual(
            len(keys),
            5,
        )

        self.assertEqual(
            Notification.objects.count(),
            5,
        )

        self.assertTrue(
            all(
                created
                for _, created in results
            ),
        )

    def test_same_user_in_different_contests_has_distinct_keys(self):

        second_participation = (
            create_eligible_participation(
                contest=create_completed_contest(),
                user=self.user,
            )
        )

        first, _ = notify_contest_closed(
            participation=self.participation,
        )

        second, _ = notify_contest_closed(
            participation=second_participation,
        )

        self.assertNotEqual(
            first.deduplication_key,
            second.deduplication_key,
        )

        self.assertEqual(
            Notification.objects.count(),
            2,
        )

    def test_different_users_have_distinct_closure_keys(self):

        second_participation = (
            create_eligible_participation(
                contest=self.contest,
            )
        )

        first, _ = notify_contest_closed(
            participation=self.participation,
        )

        second, _ = notify_contest_closed(
            participation=second_participation,
        )

        self.assertNotEqual(
            first.user_id,
            second.user_id,
        )

        self.assertNotEqual(
            first.deduplication_key,
            second.deduplication_key,
        )

    def test_notification_deduplication_key_conflict_is_rejected(self):

        key = (
            f"contest:{self.contest.pk}:"
            f"participation:{self.participation.pk}"
        )

        Notification.objects.create(
            user=create_user(),
            notification_type="contest_participation",
            title="Conflicting notification",
            deduplication_key=key,
        )

        self.assert_error(
            "notification_key_conflict",
            notify_contest_participation,
            participation=self.participation,
        )

        self.assertEqual(
            Notification.objects.count(),
            1,
        )

        self.assertFalse(
            Notification.objects.filter(
                user=self.user,
            ).exists(),
        )

class NotificationTimestampTests(ContestNotificationTestCase):

    def test_publication_before_contest_end_is_rejected(self):
        winner = self.make_winner(
            published_at=self.contest.ends_at - timedelta(seconds=1),
        )
        self.assert_error(
            "winner_not_published", notify_contest_winner, winner=winner,
        )
        self.assert_no_notifications()

    def test_delivery_before_contest_end_is_rejected(self):
        winner = self.make_winner(
            status=Status.DELIVERED,
            delivered_at=self.contest.ends_at - timedelta(seconds=1),
        )
        self.assert_error(
            "invalid_delivery_date", notify_contest_prize_delivered,
            winner=winner,
        )
        self.assert_no_notifications()

    def test_invalid_delivery_blocks_winner_notification(self):
        winner = self.make_winner(status=Status.DELIVERED)
        for timestamp in (
            None,
            self.contest.ends_at - timedelta(seconds=1),
            timezone.now() + timedelta(days=1),
        ):
            with self.subTest(timestamp=timestamp):
                winner.delivered_at = timestamp
                winner.save(update_fields=["delivered_at"])
                self.assert_error(
                    "invalid_delivery_date", notify_contest_winner,
                    winner=winner,
                )
                self.assert_no_notifications()

    def test_finalization_before_contest_end_is_rejected(self):
        # In-memory defensive validation: the database constraint
        # normally prevents this invalid timestamp from being saved.
        self.contest.results_finalized_at = (
            self.contest.ends_at - timedelta(seconds=1)
        )
        self.participation.contest = self.contest
        self.assert_error(
            "results_not_finalized", notify_contest_results,
            participation=self.participation,
        )
        self.assert_no_notifications()

    def test_publication_at_contest_end_is_accepted(self):
        winner = self.make_winner(published_at=self.contest.ends_at)
        _, created = notify_contest_winner(winner=winner)
        self.assertTrue(created)

    def test_delivery_at_contest_end_is_accepted(self):
        winner = self.make_winner(
            status=Status.DELIVERED,
            delivered_at=self.contest.ends_at,
        )
        _, created = notify_contest_prize_delivered(winner=winner)
        self.assertTrue(created)

    def test_finalization_at_contest_end_is_accepted(self):
        self.contest.results_finalized_at = self.contest.ends_at
        self.contest.save(update_fields=["results_finalized_at"])
        _, created = notify_contest_results(participation=self.participation)
        self.assertTrue(created)

# =========================================================
# CONTEST CANCELLATION NOTIFICATIONS
# =========================================================

class CancellationNotificationTests(ContestNotificationTestCase):

    def make_canceled_participation(self, contest=None, **overrides):
        if contest is None:
            contest = create_open_contest()
        defaults = {"contest": contest, "user": self.user}
        defaults.update(overrides)
        participation = create_participation(**defaults)
        participation.contest = cancel_contest(
            contest_id=contest.pk,
            operator=create_admin(),
            reason="Confidential internal cancellation reason",
        )
        return participation

    def test_cancellation_notification_before_end(self):
        participation = self.make_canceled_participation()
        contest = participation.contest
        self.assertGreater(contest.ends_at, timezone.now())
        notification = self.assert_notification(
            notify_contest_canceled(participation=participation),
            user=self.user,
            notification_type="contest_canceled",
            title="Contest canceled",
            link="/my-participations",
            key=f"contest:{contest.pk}:canceled:user:{self.user.pk}",
        )
        self.assertIn(contest.title, notification.message)
        self.assertFalse(notification.is_read)
        self.assertIsNone(notification.read_at)

    def test_internal_reason_is_not_disclosed(self):
        participation = self.make_canceled_participation()
        notification, _ = notify_contest_canceled(participation=participation)
        for value in (notification.title, notification.message, notification.link):
            self.assertNotIn(participation.contest.cancellation_reason, value)

    def test_closed_then_canceled_contest_is_notified(self):
        participation = self.make_canceled_participation(create_closed_contest())
        _, created = notify_contest_canceled(participation=participation)
        self.assertTrue(created)

    def test_non_canceled_contests_are_rejected(self):
        for factory in (create_contest, create_open_contest,
                        create_closed_contest, create_completed_contest):
            with self.subTest(factory=factory.__name__):
                participation = create_participation(contest=factory())
                self.assert_error("contest_not_canceled", notify_contest_canceled,
                                  participation=participation)
        self.assert_no_notifications()

    def test_unsaved_participation_is_rejected(self):
        self.assert_error("invalid_instance", notify_contest_canceled,
                          participation=Participation())
        self.assert_no_notifications()

    def test_rules_not_accepted_is_rejected(self):
        participation = self.make_canceled_participation(
            accepted_rules=False, is_eligible=False)
        self.assert_error("rules_not_accepted", notify_contest_canceled,
                          participation=participation)
        self.assert_no_notifications()

    def test_ineligible_participant_is_notified(self):
        participation = self.make_canceled_participation(score=2)
        self.assertFalse(participation.is_eligible)
        _, created = notify_contest_canceled(participation=participation)
        self.assertTrue(created)

    def test_inactive_user_is_skipped(self):
        participation = self.make_canceled_participation()
        self.deactivate_user()
        participation.refresh_from_db()
        self.assertEqual(notify_contest_canceled(participation=participation),
                         (None, False))
        self.assert_no_notifications()

    def test_retry_preserves_read_status_and_is_idempotent(self):
        participation = self.make_canceled_participation()
        first, created = notify_contest_canceled(participation=participation)
        self.assertTrue(created)
        first.is_read = True
        first.read_at = timezone.now()
        first.save(update_fields=["is_read", "read_at"])
        second, created = notify_contest_canceled(participation=participation)
        self.assertFalse(created)
        self.assertEqual(first.pk, second.pk)
        self.assertTrue(second.is_read)
        self.assertEqual(first.read_at, second.read_at)
        self.assertEqual(Notification.objects.count(), 1)

    def test_different_users_have_distinct_keys(self):
        first = self.make_canceled_participation()
        second = create_participation(contest=first.contest)
        a, _ = notify_contest_canceled(participation=first)
        b, _ = notify_contest_canceled(participation=second)
        self.assertNotEqual(a.user_id, b.user_id)
        self.assertNotEqual(a.deduplication_key, b.deduplication_key)
        self.assertEqual(Notification.objects.count(), 2)

    def test_same_user_in_different_contests_has_distinct_keys(self):
        first = self.make_canceled_participation()
        second = self.make_canceled_participation()
        a, _ = notify_contest_canceled(participation=first)
        b, _ = notify_contest_canceled(participation=second)
        self.assertEqual(a.user_id, b.user_id)
        self.assertNotEqual(a.deduplication_key, b.deduplication_key)
        self.assertEqual(Notification.objects.count(), 2)

    def test_existing_notifications_are_preserved(self):
        contest = create_closed_contest()
        participation = create_participation(contest=contest, user=self.user)
        original, _ = notify_contest_participation(participation=participation)
        closure, _ = notify_contest_closed(participation=participation)
        participation.contest = cancel_contest(
            contest_id=contest.pk, operator=create_admin(), reason="Internal reason")
        canceled, created = notify_contest_canceled(participation=participation)
        self.assertTrue(created)
        self.assertEqual(Notification.objects.count(), 3)
        self.assertEqual(len({original.deduplication_key, closure.deduplication_key,
                              canceled.deduplication_key}), 3)
        for previous in (original, closure):
            message = previous.message
            previous.refresh_from_db()
            self.assertEqual(previous.message, message)

    def test_conflicting_key_is_rejected(self):
        participation = self.make_canceled_participation()
        Notification.objects.create(
            user=create_user(), notification_type="contest_canceled",
            title="Conflicting notification",
            deduplication_key=(f"contest:{participation.contest_id}:"
                               f"canceled:user:{self.user.pk}"),
        )
        self.assert_error("notification_key_conflict", notify_contest_canceled,
                          participation=participation)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertFalse(Notification.objects.filter(user=self.user).exists())

