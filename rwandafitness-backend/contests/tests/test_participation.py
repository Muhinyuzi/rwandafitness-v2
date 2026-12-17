from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from contests.models import (
    Contest,
    ContestEvent,
    Participation,
    ParticipationAnswer,
)

from contests.services.participation import (
    validate_participation,
    submit_quiz_participation,
    send_participation_notification,
)

from notifications.models import Notification

from .factories import (
    create_user,
    create_contest,
    create_open_contest,
    create_upcoming_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_participation,
    create_quiz,
)


# =========================================================
# PARTICIPATION VALIDATION TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ParticipationValidationTests(TestCase):

    def setUp(self):

        self.user = create_user()

        self.contest = create_open_contest()

    def assert_validation_error(
        self,
        *,
        contest,
        user,
        accepted_rules=True,
        expected_code,
    ):

        with self.assertRaises(ValidationError) as context:

            validate_participation(
                contest=contest,
                user=user,
                accepted_rules=accepted_rules,
            )

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def test_valid_participation(self):

        result = validate_participation(
            contest=self.contest,
            user=self.user,
            accepted_rules=True,
        )

        self.assertIsNone(result)

    def test_anonymous_user_is_rejected(self):

        self.assert_validation_error(
            contest=self.contest,
            user=AnonymousUser(),
            expected_code="authentication_required",
        )

    def test_missing_user_is_rejected(self):

        self.assert_validation_error(
            contest=self.contest,
            user=None,
            expected_code="authentication_required",
        )

    def test_inactive_user_is_rejected(self):

        self.user.is_active = False

        self.user.save(
            update_fields=["is_active"],
        )

        self.assert_validation_error(
            contest=self.contest,
            user=self.user,
            expected_code="inactive_account",
        )

    def test_giveaway_is_not_supported(self):

        contest = create_open_contest(
            contest_type=Contest.ContestType.GIVEAWAY,
        )

        self.assert_validation_error(
            contest=contest,
            user=self.user,
            expected_code="unsupported_contest_type",
        )

    def test_challenge_is_not_supported(self):

        contest = create_open_contest(
            contest_type=Contest.ContestType.CHALLENGE,
        )

        self.assert_validation_error(
            contest=contest,
            user=self.user,
            expected_code="unsupported_contest_type",
        )

    def test_draft_contest_is_rejected(self):

        self.assert_validation_error(
            contest=create_contest(),
            user=self.user,
            expected_code="contest_unavailable",
        )

    def test_closed_contest_is_rejected(self):

        self.assert_validation_error(
            contest=create_closed_contest(),
            user=self.user,
            expected_code="contest_unavailable",
        )

    def test_completed_contest_is_rejected(self):

        self.assert_validation_error(
            contest=create_completed_contest(),
            user=self.user,
            expected_code="contest_unavailable",
        )

    def test_canceled_contest_is_rejected(self):

        contest = create_contest(
            status=Contest.Status.CANCELED,
        )

        self.assert_validation_error(
            contest=contest,
            user=self.user,
            expected_code="contest_unavailable",
        )

    def test_upcoming_contest_is_rejected(self):

        self.assert_validation_error(
            contest=create_upcoming_contest(),
            user=self.user,
            expected_code="contest_not_started",
        )

    def test_expired_contest_is_rejected(self):

        self.assert_validation_error(
            contest=create_expired_contest(),
            user=self.user,
            expected_code="contest_ended",
        )

    def test_rules_must_be_accepted(self):

        self.assert_validation_error(
            contest=self.contest,
            user=self.user,
            accepted_rules=False,
            expected_code="rules_not_accepted",
        )

    def test_rules_acceptance_requires_boolean_true(self):

        for value in (None, 0, 1, "true", "yes", ""):

            with self.subTest(value=value):

                self.assert_validation_error(
                    contest=self.contest,
                    user=self.user,
                    accepted_rules=value,
                    expected_code="rules_not_accepted",
                )

    def test_duplicate_participation_is_rejected(self):

        create_participation(
            contest=self.contest,
            user=self.user,
        )

        self.assert_validation_error(
            contest=self.contest,
            user=self.user,
            expected_code="already_participated",
        )

    def test_participation_in_another_contest_is_allowed(self):

        another_contest = create_open_contest()

        create_participation(
            contest=another_contest,
            user=self.user,
        )

        validate_participation(
            contest=self.contest,
            user=self.user,
            accepted_rules=True,
        )


# =========================================================
# QUIZ SUBMISSION TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class QuizSubmissionTests(TestCase):

    def setUp(self):

        self.user = create_user()

        self.quiz = create_quiz(
            question_count=5,
            points_per_question=2,
        )

        self.contest = self.quiz["contest"]

        self.questions = self.quiz["questions"]

        self.correct_choices = self.quiz["correct_choices"]

        self.incorrect_choices = self.quiz["incorrect_choices"]

        self.correct_answers = {
            question.pk: choice.pk
            for question, choice in zip(
                self.questions,
                self.correct_choices,
            )
        }

        self.incorrect_answers = {
            question.pk: choice.pk
            for question, choice in zip(
                self.questions,
                self.incorrect_choices,
            )
        }

    def submit(self, **overrides):

        defaults = {
            "contest_id": self.contest.pk,
            "user": self.user,
            "answers": self.correct_answers,
            "accepted_rules": True,
        }

        defaults.update(overrides)

        return submit_quiz_participation(
            **defaults,
        )

    def assert_no_submission(self):

        self.assertFalse(
            Participation.objects.filter(
                contest=self.contest,
                user=self.user,
            ).exists()
        )

        self.assertFalse(
            ParticipationAnswer.objects.filter(
                participation__contest=self.contest,
                participation__user=self.user,
            ).exists()
        )

        self.assertFalse(
            ContestEvent.objects.filter(
                contest=self.contest,
                user=self.user,
                event_type=ContestEvent.EventType.SUBMIT,
            ).exists()
        )

        self.assertFalse(
            Notification.objects.filter(
                user=self.user,
                notification_type="contest_participation",
            ).exists()
        )

    # -----------------------------------------------------
    # SUCCESSFUL SUBMISSION
    # -----------------------------------------------------

    def test_successful_submission(self):

        participation = self.submit()

        self.assertIsNotNone(participation.pk)

        self.assertEqual(
            participation.contest_id,
            self.contest.pk,
        )

        self.assertEqual(
            participation.user_id,
            self.user.pk,
        )

        self.assertTrue(
            participation.accepted_rules,
        )

    def test_perfect_score_is_eligible(self):

        participation = self.submit()

        self.assertEqual(participation.score, 10)

        self.assertEqual(
            participation.maximum_score,
            10,
        )

        self.assertEqual(
            participation.score_percentage,
            Decimal("100.00"),
        )

        self.assertTrue(
            participation.is_eligible,
        )

    def test_all_incorrect_answers(self):

        participation = self.submit(
            answers=self.incorrect_answers,
        )

        self.assertEqual(participation.score, 0)

        self.assertEqual(
            participation.maximum_score,
            10,
        )

        self.assertEqual(
            participation.score_percentage,
            Decimal("0.00"),
        )

        self.assertFalse(
            participation.is_eligible,
        )

    def test_partial_score_is_not_eligible(self):

        answers = self.correct_answers.copy()

        answers[self.questions[0].pk] = (
            self.incorrect_choices[0].pk
        )

        participation = self.submit(
            answers=answers,
        )

        self.assertEqual(participation.score, 8)

        self.assertEqual(
            participation.score_percentage,
            Decimal("80.00"),
        )

        self.assertFalse(
            participation.is_eligible,
        )

    def test_score_equal_to_threshold_is_eligible(self):

        self.contest.minimum_score_percentage = 80

        self.contest.save(
            update_fields=[
                "minimum_score_percentage",
            ],
        )

        answers = self.correct_answers.copy()

        answers[self.questions[0].pk] = (
            self.incorrect_choices[0].pk
        )

        participation = self.submit(
            answers=answers,
        )

        self.assertEqual(
            participation.score_percentage,
            Decimal("80.00"),
        )

        self.assertTrue(
            participation.is_eligible,
        )

    def test_score_above_threshold_is_eligible(self):

        self.contest.minimum_score_percentage = 60

        self.contest.save(
            update_fields=[
                "minimum_score_percentage",
            ],
        )

        answers = self.correct_answers.copy()

        answers[self.questions[0].pk] = (
            self.incorrect_choices[0].pk
        )

        participation = self.submit(
            answers=answers,
        )

        self.assertTrue(
            participation.is_eligible,
        )

    # -----------------------------------------------------
    # PERSISTED ANSWERS
    # -----------------------------------------------------

    def test_all_answers_are_saved(self):

        participation = self.submit()

        self.assertEqual(
            participation.answers.count(),
            5,
        )

    def test_correct_answers_receive_question_points(self):

        participation = self.submit()

        for answer in participation.answers.all():

            self.assertTrue(answer.is_correct)

            self.assertEqual(
                answer.points_awarded,
                2,
            )

    def test_incorrect_answers_receive_zero_points(self):

        participation = self.submit(
            answers=self.incorrect_answers,
        )

        for answer in participation.answers.all():

            self.assertFalse(answer.is_correct)

            self.assertEqual(
                answer.points_awarded,
                0,
            )

    def test_selected_choices_are_saved_correctly(self):

        participation = self.submit()

        saved_answers = dict(
            participation.answers.values_list(
                "question_id",
                "selected_choice_id",
            )
        )

        self.assertEqual(
            saved_answers,
            self.correct_answers,
        )

    # -----------------------------------------------------
    # INVALID SUBMISSIONS
    # -----------------------------------------------------

    def test_unknown_contest_is_rejected(self):

        with self.assertRaises(ValidationError) as context:

            self.submit(contest_id=-1)

        self.assertEqual(
            context.exception.code,
            "contest_not_found",
        )

        self.assert_no_submission()

    def test_anonymous_submission_is_rejected(self):

        with self.assertRaises(ValidationError) as context:

            self.submit(
                user=AnonymousUser(),
            )

        self.assertEqual(
            context.exception.code,
            "authentication_required",
        )

        self.assert_no_submission()

    def test_submission_without_rules_acceptance_is_rejected(self):

        with self.assertRaises(ValidationError) as context:

            self.submit(
                accepted_rules=False,
            )

        self.assertEqual(
            context.exception.code,
            "rules_not_accepted",
        )

        self.assert_no_submission()

    def test_duplicate_submission_is_rejected(self):

        participation = self.submit()

        with self.assertRaises(ValidationError) as context:

            self.submit()

        self.assertEqual(
            context.exception.code,
            "already_participated",
        )

        self.assertEqual(
            Participation.objects.filter(
                contest=self.contest,
                user=self.user,
            ).count(),
            1,
        )

        self.assertEqual(
            participation.answers.count(),
            5,
        )

        self.assertEqual(
            ContestEvent.objects.filter(
                contest=self.contest,
                user=self.user,
                event_type=ContestEvent.EventType.SUBMIT,
            ).count(),
            1,
        )

    def test_multiple_users_can_submit_same_quiz(self):

        another_user = create_user()

        first = self.submit()

        second = self.submit(
            user=another_user,
        )

        self.assertNotEqual(
            first.pk,
            second.pk,
        )

        self.assertEqual(
            self.contest.participations.count(),
            2,
        )

    # -----------------------------------------------------
    # TRUSTED SUBMISSION EVENTS
    # -----------------------------------------------------

    def test_submission_creates_marketing_event(self):

        self.submit()

        event = ContestEvent.objects.get(
            contest=self.contest,
            user=self.user,
            event_type=ContestEvent.EventType.SUBMIT,
        )

        self.assertEqual(
            event.user_id,
            self.user.pk,
        )

        self.assertEqual(
            event.contest_id,
            self.contest.pk,
        )

    def test_failed_submission_does_not_create_event(self):

        with self.assertRaises(ValidationError):

            self.submit(
                accepted_rules=False,
            )

        self.assertFalse(
            ContestEvent.objects.filter(
                contest=self.contest,
                event_type=ContestEvent.EventType.SUBMIT,
            ).exists()
        )

    # -----------------------------------------------------
    # PARTICIPATION NOTIFICATIONS
    # -----------------------------------------------------

    def test_notification_is_scheduled_after_commit(self):

        with patch(
            "contests.services.participation."
            "send_participation_notification"
        ) as mocked_notification:

            with self.captureOnCommitCallbacks(
                execute=False,
            ) as callbacks:

                participation = self.submit()

                mocked_notification.assert_not_called()

            self.assertEqual(len(callbacks), 1)

            callbacks[0]()

            mocked_notification.assert_called_once_with(
                participation_id=participation.pk,
            )

    def test_submission_creates_notification_after_commit(self):

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            participation = self.submit()

        notification = Notification.objects.get(
            user=self.user,
            notification_type="contest_participation",
        )

        self.assertEqual(
            notification.deduplication_key,
            (
                f"contest:{self.contest.pk}:"
                f"participation:{participation.pk}"
            ),
        )

        self.assertEqual(
            notification.link,
            "/my-participations",
        )

    def test_participation_notification_is_idempotent(self):

        with self.captureOnCommitCallbacks(
            execute=True,
        ):

            participation = self.submit()

        send_participation_notification(
            participation_id=participation.pk,
        )

        send_participation_notification(
            participation_id=participation.pk,
        )

        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type="contest_participation",
            ).count(),
            1,
        )

    def test_failed_submission_does_not_schedule_notification(self):

        with self.captureOnCommitCallbacks(
            execute=False,
        ) as callbacks:

            with self.assertRaises(ValidationError):

                self.submit(
                    accepted_rules=False,
                )

        self.assertEqual(len(callbacks), 0)

        self.assert_no_submission()

    def test_notification_failure_does_not_undo_participation(self):

        with patch(
            "contests.services.participation."
            "notify_contest_participation",
            side_effect=RuntimeError(
                "Simulated notification failure",
            ),
        ):

            with self.assertLogs(
                "contests.services.participation",
                level="ERROR",
            ):

                with self.captureOnCommitCallbacks(
                    execute=True,
                ):

                    participation = self.submit()

        self.assertTrue(
            Participation.objects.filter(
                pk=participation.pk,
            ).exists()
        )

        self.assertEqual(
            participation.answers.count(),
            5,
        )

        self.assertFalse(
            Notification.objects.filter(
                user=self.user,
                notification_type="contest_participation",
            ).exists()
        )

        # A later reconciliation can recover the notification.

        send_participation_notification(
            participation_id=participation.pk,
        )

        self.assertEqual(
            Notification.objects.filter(
                user=self.user,
                notification_type="contest_participation",
            ).count(),
            1,
        )

    # -----------------------------------------------------
    # TRANSACTION ROLLBACK
    # -----------------------------------------------------

    def test_answer_storage_failure_rolls_back_participation(self):

        with patch(
            "contests.services.participation."
            "ParticipationAnswer.objects.bulk_create",
            side_effect=RuntimeError(
                "Simulated answer storage failure",
            ),
        ):

            with self.captureOnCommitCallbacks(
                execute=False,
            ) as callbacks:

                with self.assertRaises(RuntimeError):

                    self.submit()

        self.assertEqual(len(callbacks), 0)

        self.assert_no_submission()

    def test_event_failure_rolls_back_entire_submission(self):

        with patch(
            "contests.services.participation."
            "register_submission_event",
            side_effect=RuntimeError(
                "Simulated event storage failure",
            ),
        ):

            with self.captureOnCommitCallbacks(
                execute=False,
            ) as callbacks:

                with self.assertRaises(RuntimeError):

                    self.submit()

        self.assertEqual(len(callbacks), 0)

        self.assert_no_submission()

    def test_submission_can_be_retried_after_rollback(self):

        with patch(
            "contests.services.participation."
            "register_submission_event",
            side_effect=RuntimeError(
                "Simulated temporary failure",
            ),
        ):

            with self.assertRaises(RuntimeError):

                self.submit()

        self.assert_no_submission()

        participation = self.submit()

        self.assertIsNotNone(participation.pk)

        self.assertEqual(
            participation.answers.count(),
            5,
        )


# =========================================================
# PARTICIPATION NOTIFICATION RECOVERY TESTS
# =========================================================

@override_settings(CONTESTS_AUTOMATION_ENABLED=False)
class ParticipationNotificationRecoveryTests(TestCase):

    def test_inactive_user_does_not_receive_notification(self):

        user = create_user(
            is_active=False,
        )

        contest = create_open_contest()

        participation = create_participation(
            contest=contest,
            user=user,
        )

        send_participation_notification(
            participation_id=participation.pk,
        )

        self.assertFalse(
            Notification.objects.filter(
                user=user,
                notification_type="contest_participation",
            ).exists()
        )

    def test_reactivated_user_can_receive_notification(self):

        user = create_user(
            is_active=False,
        )

        contest = create_open_contest()

        participation = create_participation(
            contest=contest,
            user=user,
        )

        send_participation_notification(
            participation_id=participation.pk,
        )

        user.is_active = True

        user.save(
            update_fields=["is_active"],
        )

        send_participation_notification(
            participation_id=participation.pk,
        )

        self.assertEqual(
            Notification.objects.filter(
                user=user,
                notification_type="contest_participation",
            ).count(),
            1,
        )

    def test_participation_without_accepted_rules_is_not_notified(self):

        contest = create_open_contest()

        participation = create_participation(
            contest=contest,
            accepted_rules=False,
            is_eligible=False,
        )

        with self.assertLogs(
            "contests.services.participation",
            level="ERROR",
        ):

            send_participation_notification(
                participation_id=participation.pk,
            )

        self.assertFalse(
            Notification.objects.filter(
                user=participation.user,
                notification_type="contest_participation",
            ).exists()
        )

    def test_missing_participation_is_handled_safely(self):

        with self.assertLogs(
            "contests.services.participation",
            level="ERROR",
        ):

            send_participation_notification(
                participation_id=-1,
            )