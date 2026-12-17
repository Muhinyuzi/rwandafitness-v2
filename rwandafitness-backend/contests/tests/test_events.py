
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import TestCase, SimpleTestCase, override_settings

from contests.models import (
    Contest,
    ContestEvent,
    Participation,
)

from contests.services.events import (
    normalize_session_key,
    validate_client_event_type,
    register_contest_event,
    register_submission_event,
)

from .factories import (
    create_user,
    create_contest,
    create_open_contest,
    create_upcoming_contest,
    create_expired_contest,
    create_closed_contest,
    create_completed_contest,
    create_sponsor,
    create_contest_sponsor,
    create_eligible_participation,
    create_participation,
)


EventType = ContestEvent.EventType


# =========================================================
# INPUT VALIDATION
# =========================================================

class EventInputValidationTests(SimpleTestCase):

    def assert_error(
        self,
        expected_code,
        operation,
        *args,
        **kwargs,
    ):

        with self.assertRaises(ValidationError) as context:
            operation(*args, **kwargs)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

    def test_allowed_client_event_types(self):

        for event_type in (
            EventType.VIEW,
            EventType.START,
            EventType.SHARE,
            EventType.SPONSOR_CLICK,
        ):

            with self.subTest(event_type=event_type):

                self.assertIsNone(
                    validate_client_event_type(
                        event_type,
                    )
                )

    def test_server_event_types_are_rejected(self):

        for event_type in (
            EventType.SUBMIT,
            EventType.GYM_PROFILE_CLICK,
            EventType.COACH_PROFILE_CLICK,
        ):

            with self.subTest(event_type=event_type):

                self.assert_error(
                    "invalid_event_type",
                    validate_client_event_type,
                    event_type,
                )

    def test_invalid_event_types_are_rejected(self):

        for value in (
            None,
            True,
            False,
            1,
            1.0,
            [],
            {},
            "",
            "invalid",
        ):

            with self.subTest(value=value):

                self.assert_error(
                    "invalid_event_type",
                    validate_client_event_type,
                    value,
                )

    def test_session_key_is_trimmed(self):

        self.assertEqual(
            normalize_session_key("  visitor-123  "),
            "visitor-123",
        )

    def test_none_session_key_becomes_empty(self):

        self.assertEqual(
            normalize_session_key(None),
            "",
        )

    def test_invalid_session_key_types_are_rejected(self):

        for value in (
            True,
            False,
            1,
            1.0,
            [],
            {},
        ):

            with self.subTest(value=value):

                self.assert_error(
                    "invalid_session_key",
                    normalize_session_key,
                    value,
                )

    def test_maximum_session_key_length_is_accepted(self):

        value = "a" * 64

        self.assertEqual(
            normalize_session_key(value),
            value,
        )

    def test_oversized_session_key_is_rejected(self):

        self.assert_error(
            "invalid_session_key",
            normalize_session_key,
            "a" * 65,
        )


# =========================================================
# SHARED DATABASE TEST CASE
# =========================================================

@override_settings(
    CONTESTS_AUTOMATION_ENABLED=False,
    NEWSLETTER_SENDING_ENABLED=False,
    PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ],
)
class EventTestCase(TestCase):

    def setUp(self):

        self.contest = create_open_contest()

        self.user = create_user()

    def register(self, **overrides):

        kwargs = {
            "contest_id": self.contest.pk,
            "event_type": EventType.VIEW,
            "user": self.user,
        }

        kwargs.update(overrides)

        return register_contest_event(
            **kwargs,
        )

    def assert_error(
        self,
        expected_code,
        operation,
        **kwargs,
    ):

        original_count = ContestEvent.objects.count()

        with self.assertRaises(ValidationError) as context:
            operation(**kwargs)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

        self.assertEqual(
            ContestEvent.objects.count(),
            original_count,
        )


# =========================================================
# EVENT IDENTITY
# =========================================================

class EventIdentityTests(EventTestCase):

    def test_authenticated_view_event(self):

        event = self.register()

        self.assertEqual(
            event.contest_id,
            self.contest.pk,
        )

        self.assertEqual(
            event.user_id,
            self.user.pk,
        )

        self.assertEqual(
            event.event_type,
            EventType.VIEW,
        )

        self.assertIsNone(event.sponsor_id)

        self.assertEqual(event.session_key, "")

        self.assertTrue(
            ContestEvent.objects.filter(
                pk=event.pk,
            ).exists()
        )

    def test_anonymous_view_event(self):

        event = self.register(
            user=None,
            session_key="visitor-123",
        )

        self.assertIsNone(event.user_id)

        self.assertEqual(
            event.session_key,
            "visitor-123",
        )

        self.assertEqual(
            event.contest_id,
            self.contest.pk,
        )

    def test_anonymous_user_is_normalized(self):

        event = self.register(
            user=AnonymousUser(),
            session_key="visitor-123",
        )

        self.assertIsNone(event.user_id)

        self.assertEqual(
            event.session_key,
            "visitor-123",
        )

    def test_anonymous_event_requires_session(self):

        for session_key in (
            "",
            None,
            "   ",
        ):

            with self.subTest(
                session_key=session_key,
            ):

                self.assert_error(
                    "session_required",
                    self.register,
                    user=None,
                    session_key=session_key,
                )

    def test_inactive_user_is_rejected(self):

        inactive_user = create_user(
            is_active=False,
        )

        self.assert_error(
            "inactive_account",
            self.register,
            user=inactive_user,
            session_key="visitor-123",
        )

    def test_authenticated_event_preserves_session(self):

        event = self.register(
            session_key="  visitor-123  ",
        )

        self.assertEqual(
            event.user_id,
            self.user.pk,
        )

        self.assertEqual(
            event.session_key,
            "visitor-123",
        )


# =========================================================
# CONTEST STATE VALIDATION
# =========================================================

class EventContestStateTests(EventTestCase):

    def test_missing_contest_is_rejected(self):

        self.assert_error(
            "contest_not_found",
            self.register,
            contest_id=999999,
        )

    def test_non_public_contests_are_rejected(self):

        for status in (
            Contest.Status.DRAFT,
            Contest.Status.CANCELED,
        ):

            contest = create_contest(
                status=status,
            )

            with self.subTest(status=status):

                self.assert_error(
                    "contest_not_found",
                    self.register,
                    contest_id=contest.pk,
                )

    def test_public_contests_accept_view_events(self):

        for factory in (
            create_upcoming_contest,
            create_open_contest,
            create_expired_contest,
            create_closed_contest,
            create_completed_contest,
        ):

            contest = factory()

            with self.subTest(
                contest_id=contest.pk,
            ):

                event = self.register(
                    contest_id=contest.pk,
                )

                self.assertEqual(
                    event.contest_id,
                    contest.pk,
                )

    def test_open_contest_accepts_start_event(self):

        event = self.register(
            event_type=EventType.START,
        )

        self.assertEqual(
            event.event_type,
            EventType.START,
        )

    def test_unavailable_contests_reject_start_event(self):

        for factory in (
            create_upcoming_contest,
            create_expired_contest,
            create_closed_contest,
            create_completed_contest,
        ):

            contest = factory()

            with self.subTest(
                contest_id=contest.pk,
            ):

                self.assert_error(
                    "contest_not_open",
                    self.register,
                    contest_id=contest.pk,
                    event_type=EventType.START,
                )

    def test_public_contests_accept_share_events(self):

        for factory in (
            create_upcoming_contest,
            create_open_contest,
            create_expired_contest,
            create_closed_contest,
            create_completed_contest,
        ):

            contest = factory()

            with self.subTest(
                contest_id=contest.pk,
            ):

                event = self.register(
                    contest_id=contest.pk,
                    event_type=EventType.SHARE,
                )

                self.assertEqual(
                    event.event_type,
                    EventType.SHARE,
                )


# =========================================================
# SPONSOR EVENTS
# =========================================================

class SponsorEventTests(EventTestCase):

    def setUp(self):

        super().setUp()

        self.contest_sponsor = (
            create_contest_sponsor(
                contest=self.contest,
            )
        )

        self.sponsor = self.contest_sponsor.sponsor

    def click(self, **overrides):

        kwargs = {
            "event_type": EventType.SPONSOR_CLICK,
            "sponsor_id": self.sponsor.pk,
        }

        kwargs.update(overrides)

        return self.register(**kwargs)

    def test_authenticated_sponsor_click(self):

        event = self.click()

        self.assertEqual(
            event.event_type,
            EventType.SPONSOR_CLICK,
        )

        self.assertEqual(
            event.sponsor_id,
            self.sponsor.pk,
        )

        self.assertEqual(
            event.contest_id,
            self.contest.pk,
        )

        self.assertEqual(
            event.user_id,
            self.user.pk,
        )

    def test_anonymous_sponsor_click(self):

        event = self.click(
            user=None,
            session_key="visitor-123",
        )

        self.assertIsNone(event.user_id)

        self.assertEqual(
            event.sponsor_id,
            self.sponsor.pk,
        )

        self.assertEqual(
            event.session_key,
            "visitor-123",
        )

    def test_sponsor_is_required(self):

        self.assert_error(
            "sponsor_required",
            self.click,
            sponsor_id=None,
        )

    def test_invalid_sponsor_identifiers_are_rejected(self):

        for value in (
            True,
            False,
            0,
            -1,
            1.5,
            float(self.sponsor.pk),
            str(self.sponsor.pk),
            [],
            {},
        ):

            with self.subTest(value=value):

                self.assert_error(
                    "invalid_sponsor_id",
                    self.click,
                    sponsor_id=value,
                )

    def test_unassociated_sponsor_is_rejected(self):

        sponsor = create_sponsor()

        self.assert_error(
            "invalid_contest_sponsor",
            self.click,
            sponsor_id=sponsor.pk,
        )

    def test_foreign_contest_sponsor_is_rejected(self):

        foreign_contest = create_open_contest()

        foreign_sponsor = create_contest_sponsor(
            contest=foreign_contest,
        ).sponsor

        self.assert_error(
            "invalid_contest_sponsor",
            self.click,
            sponsor_id=foreign_sponsor.pk,
        )

    def test_inactive_sponsor_is_rejected(self):

        self.sponsor.is_active = False

        self.sponsor.save(
            update_fields=["is_active"],
        )

        self.assert_error(
            "invalid_contest_sponsor",
            self.click,
        )

    def test_other_event_types_reject_sponsor(self):

        for event_type in (
            EventType.VIEW,
            EventType.START,
            EventType.SHARE,
        ):

            with self.subTest(
                event_type=event_type,
            ):

                self.assert_error(
                    "unexpected_sponsor",
                    self.register,
                    event_type=event_type,
                    sponsor_id=self.sponsor.pk,
                )

    def test_repeated_sponsor_clicks_are_recorded(self):

        first = self.click()

        second = self.click()

        self.assertNotEqual(
            first.pk,
            second.pk,
        )

        self.assertEqual(
            ContestEvent.objects.filter(
                contest=self.contest,
                sponsor=self.sponsor,
                user=self.user,
                event_type=EventType.SPONSOR_CLICK,
            ).count(),
            2,
        )

    def test_sponsor_clicks_are_allowed_after_closure(self):

        for factory in (
            create_closed_contest,
            create_completed_contest,
        ):

            contest = factory()

            create_contest_sponsor(
                contest=contest,
                sponsor=self.sponsor,
            )

            with self.subTest(
                contest_id=contest.pk,
            ):

                event = self.click(
                    contest_id=contest.pk,
                )

                self.assertEqual(
                    event.contest_id,
                    contest.pk,
                )

                self.assertEqual(
                    event.sponsor_id,
                    self.sponsor.pk,
                )


# =========================================================
# TRUSTED SUBMISSION EVENTS
# =========================================================

class SubmissionEventTests(EventTestCase):

    def make_participation(self, **overrides):

        kwargs = {
            "contest": self.contest,
            "user": self.user,
        }

        kwargs.update(overrides)

        return create_eligible_participation(
            **kwargs,
        )

    def test_submission_event_uses_participation_identity(self):

        participation = self.make_participation()

        event = register_submission_event(
            participation=participation,
        )

        self.assertEqual(
            event.event_type,
            EventType.SUBMIT,
        )

        self.assertEqual(
            event.contest_id,
            participation.contest_id,
        )

        self.assertEqual(
            event.user_id,
            participation.user_id,
        )

        self.assertIsNone(event.sponsor_id)

        self.assertEqual(event.session_key, "")

    def test_submission_event_is_idempotent(self):

        participation = self.make_participation()

        first = register_submission_event(
            participation=participation,
        )

        second = register_submission_event(
            participation=participation,
        )

        self.assertEqual(
            first.pk,
            second.pk,
        )

        self.assertEqual(
            ContestEvent.objects.filter(
                contest=self.contest,
                user=self.user,
                event_type=EventType.SUBMIT,
            ).count(),
            1,
        )

    def test_unsaved_participation_is_rejected(self):

        participation = Participation(
            contest=self.contest,
            user=self.user,
        )

        self.assert_error(
            "participation_not_saved",
            register_submission_event,
            participation=participation,
        )

    def test_missing_participation_is_rejected(self):

        participation = Participation(
            pk=999999,
            contest=self.contest,
            user=self.user,
        )

        self.assert_error(
            "participation_not_found",
            register_submission_event,
            participation=participation,
        )

    def test_unaccepted_rules_are_rejected(self):

        participation = create_participation(
            contest=self.contest,
            user=self.user,
            accepted_rules=False,
            is_eligible=False,
        )

        self.assert_error(
            "rules_not_accepted",
            register_submission_event,
            participation=participation,
        )
