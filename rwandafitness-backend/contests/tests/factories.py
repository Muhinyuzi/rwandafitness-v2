from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from itertools import count

from django.contrib.auth import get_user_model
from django.utils import timezone

from contests.models import (
    Sponsor,
    Contest,
    ContestTranslation,
    ContestSponsor,
    Prize,
    Question,
    Choice,
    Participation,
    ParticipationAnswer,
    ContestDraw,
    Winner,
    ContestNotificationJob,
)


User = get_user_model()

_sequence = count(1)

TEST_PASSWORD = "TestPassword123!"


# =========================================================
# COMMON HELPERS
# =========================================================

def next_sequence() -> int:

    return next(_sequence)


# =========================================================
# USERS
# =========================================================

def create_user(**overrides):

    number = next_sequence()

    defaults = {
        "username": f"test-user-{number}",
        "email": f"user-{number}@example.com",
        "full_name": f"Test User {number}",
        "role": "client",
        "is_active": True,
        "email_verified": True,
    }

    defaults.update(overrides)

    password = defaults.pop(
        "password",
        TEST_PASSWORD,
    )

    return User.objects.create_user(
        password=password,
        **defaults,
    )


def create_admin(**overrides):

    defaults = {
        "role": "admin",
        "is_staff": True,
        "is_superuser": True,
    }

    defaults.update(overrides)

    return create_user(**defaults)


def create_staff(**overrides):

    defaults = {
        "role": "admin",
        "is_staff": True,
        "is_superuser": False,
    }

    defaults.update(overrides)

    return create_user(**defaults)


# =========================================================
# SPONSORS
# =========================================================

def create_sponsor(**overrides):

    number = next_sequence()

    defaults = {
        "name": f"Test Sponsor {number}",
        "slug": f"test-sponsor-{number}",
        "sponsor_type": Sponsor.SponsorType.BUSINESS,
        "is_active": True,
    }

    defaults.update(overrides)

    return Sponsor.objects.create(**defaults)


def create_contest_sponsor(
    *,
    contest,
    sponsor=None,
    **overrides,
):

    if sponsor is None:
        sponsor = create_sponsor()

    defaults = {
        "contest": contest,
        "sponsor": sponsor,
        "role": ContestSponsor.SponsorRole.PARTNER,
        "display_order": 0,
    }

    defaults.update(overrides)

    return ContestSponsor.objects.create(**defaults)


# =========================================================
# CONTESTS
# =========================================================

def create_contest(**overrides):

    number = next_sequence()

    now = timezone.now()

    defaults = {
        "title": f"Test Contest {number}",
        "slug": f"test-contest-{number}",
        "contest_type": Contest.ContestType.QUIZ,
        "status": Contest.Status.DRAFT,
        "starts_at": now - timedelta(days=1),
        "ends_at": now + timedelta(days=1),
        "minimum_score_percentage": 100,
        "is_featured": False,
    }

    defaults.update(overrides)

    defaults.setdefault(
        "draw_at",
        defaults["ends_at"] + timedelta(hours=1),
    )

    return Contest.objects.create(**defaults)


def create_open_contest(**overrides):

    defaults = {
        "status": Contest.Status.PUBLISHED,
    }

    defaults.update(overrides)

    return create_contest(**defaults)


def create_upcoming_contest(**overrides):

    now = timezone.now()

    defaults = {
        "status": Contest.Status.PUBLISHED,
        "starts_at": now + timedelta(days=1),
        "ends_at": now + timedelta(days=7),
    }

    defaults.update(overrides)

    return create_contest(**defaults)


def create_expired_contest(**overrides):

    now = timezone.now()

    defaults = {
        "status": Contest.Status.PUBLISHED,
        "starts_at": now - timedelta(days=7),
        "ends_at": now - timedelta(days=1),
    }

    defaults.update(overrides)

    return create_contest(**defaults)


def create_closed_contest(**overrides):

    defaults = {
        "status": Contest.Status.CLOSED,
    }

    defaults.update(overrides)

    return create_expired_contest(**defaults)


def create_completed_contest(**overrides):

    defaults = {
        "status": Contest.Status.COMPLETED,
    }

    defaults.update(overrides)

    return create_expired_contest(**defaults)


def create_finalized_contest(**overrides):

    defaults = {
        "results_finalized_at": timezone.now(),
    }

    defaults.update(overrides)

    return create_completed_contest(**defaults)


# =========================================================
# CONTEST TRANSLATIONS
# =========================================================

def create_contest_translation(
    *,
    contest,
    language="en",
    **overrides,
):

    defaults = {
        "contest": contest,
        "language": language,
        "title": contest.title,
        "excerpt": "Test contest excerpt.",
        "description": "Test contest description.",
        "rules": "Test contest participation rules.",
    }

    defaults.update(overrides)

    return ContestTranslation.objects.create(
        **defaults,
    )


# =========================================================
# PRIZES
# =========================================================

def create_prize(
    *,
    contest,
    **overrides,
):

    number = next_sequence()

    defaults = {
        "contest": contest,
        "name": f"Test Prize {number}",
        "description": "Test prize description.",
        "quantity": 1,
        "estimated_value": Decimal("30000.00"),
        "display_order": 0,
    }

    defaults.update(overrides)

    return Prize.objects.create(**defaults)


# =========================================================
# QUESTIONS
# =========================================================

def create_question(
    *,
    contest,
    **overrides,
):

    number = next_sequence()

    defaults = {
        "contest": contest,
        "text": f"Test Question {number}?",
        "explanation": "Test answer explanation.",
        "points": 1,
        "display_order": 0,
    }

    defaults.update(overrides)

    return Question.objects.create(**defaults)


# =========================================================
# ANSWER CHOICES
# =========================================================

def create_choice(
    *,
    question,
    **overrides,
):

    number = next_sequence()

    defaults = {
        "question": question,
        "text": f"Test Choice {number}",
        "is_correct": False,
        "display_order": 0,
    }

    defaults.update(overrides)

    return Choice.objects.create(**defaults)


def create_question_with_choices(
    *,
    contest,
    points=1,
    display_order=0,
):

    question = create_question(
        contest=contest,
        points=points,
        display_order=display_order,
    )

    correct_choice = create_choice(
        question=question,
        text="Correct answer",
        is_correct=True,
        display_order=1,
    )

    incorrect_choice = create_choice(
        question=question,
        text="Incorrect answer",
        is_correct=False,
        display_order=2,
    )

    return (
        question,
        correct_choice,
        incorrect_choice,
    )


# =========================================================
# COMPLETE QUIZ
# =========================================================

def create_quiz(
    *,
    question_count=5,
    points_per_question=1,
    prize_quantity=1,
    **contest_overrides,
):

    contest = create_open_contest(
        **contest_overrides,
    )

    translation = create_contest_translation(
        contest=contest,
    )

    prize = create_prize(
        contest=contest,
        quantity=prize_quantity,
    )

    questions = []
    correct_choices = []
    incorrect_choices = []

    for index in range(question_count):

        (
            question,
            correct_choice,
            incorrect_choice,
        ) = create_question_with_choices(
            contest=contest,
            points=points_per_question,
            display_order=index + 1,
        )

        questions.append(question)

        correct_choices.append(correct_choice)

        incorrect_choices.append(incorrect_choice)

    return {
        "contest": contest,
        "translation": translation,
        "prize": prize,
        "questions": questions,
        "correct_choices": correct_choices,
        "incorrect_choices": incorrect_choices,
        "maximum_score": (
            question_count * points_per_question
        ),
    }


# =========================================================
# PARTICIPATIONS
# =========================================================

def create_participation(
    *,
    contest,
    user=None,
    **overrides,
):

    if user is None:
        user = create_user()

    defaults = {
        "contest": contest,
        "user": user,
        "score": 5,
        "maximum_score": 5,
        "accepted_rules": True,
    }

    defaults.update(overrides)

    score = defaults["score"]

    maximum_score = defaults["maximum_score"]

    if maximum_score:

        percentage = (
            Decimal(score)
            * Decimal("100")
            / Decimal(maximum_score)
        ).quantize(
            Decimal("0.01"),
        )

    else:

        percentage = Decimal("0.00")

    defaults.setdefault(
        "score_percentage",
        percentage,
    )

    defaults.setdefault(
        "is_eligible",
        (
            defaults["accepted_rules"]
            and maximum_score > 0
            and defaults["score_percentage"]
            >= contest.minimum_score_percentage
        ),
    )

    return Participation.objects.create(
        **defaults,
    )


def create_eligible_participation(
    *,
    contest,
    user=None,
    **overrides,
):

    defaults = {
        "score": 5,
        "maximum_score": 5,
        "score_percentage": Decimal("100.00"),
        "is_eligible": True,
        "accepted_rules": True,
    }

    defaults.update(overrides)

    return create_participation(
        contest=contest,
        user=user,
        **defaults,
    )


def create_ineligible_participation(
    *,
    contest,
    user=None,
    **overrides,
):

    defaults = {
        "score": 2,
        "maximum_score": 5,
        "score_percentage": Decimal("40.00"),
        "is_eligible": False,
        "accepted_rules": True,
    }

    defaults.update(overrides)

    return create_participation(
        contest=contest,
        user=user,
        **defaults,
    )


# =========================================================
# PARTICIPATION ANSWERS
# =========================================================

def create_participation_answer(
    *,
    participation,
    question,
    selected_choice,
    **overrides,
):

    defaults = {
        "participation": participation,
        "question": question,
        "selected_choice": selected_choice,
        "is_correct": selected_choice.is_correct,
        "points_awarded": (
            question.points
            if selected_choice.is_correct
            else 0
        ),
    }

    defaults.update(overrides)

    return ParticipationAnswer.objects.create(
        **defaults,
    )


# =========================================================
# CONTEST DRAWS
# =========================================================

def create_draw(
    *,
    contest,
    **overrides,
):

    defaults = {
        "contest": contest,
        "eligible_participants_count": 1,
        "winners_count": 1,
        "audit_data": {},
    }

    defaults.update(overrides)

    return ContestDraw.objects.create(**defaults)


# =========================================================
# WINNERS
# =========================================================

def create_winner(
    *,
    draw,
    participation=None,
    prize=None,
    **overrides,
):

    contest = draw.contest

    if participation is None:

        participation = create_eligible_participation(
            contest=contest,
        )

    if prize is None:

        prize = create_prize(
            contest=contest,
        )

    defaults = {
        "draw": draw,
        "participation": participation,
        "prize": prize,
        "status": Winner.Status.SELECTED,
        "is_published": False,
        "published_at": None,
        "delivered_at": None,
    }

    defaults.update(overrides)

    return Winner.objects.create(**defaults)


def create_confirmed_winner(
    *,
    draw,
    **overrides,
):

    defaults = {
        "status": Winner.Status.CONFIRMED,
    }

    defaults.update(overrides)

    return create_winner(
        draw=draw,
        **defaults,
    )


def create_published_winner(
    *,
    draw,
    **overrides,
):

    defaults = {
        "status": Winner.Status.CONFIRMED,
        "is_published": True,
        "published_at": timezone.now(),
    }

    defaults.update(overrides)

    return create_winner(
        draw=draw,
        **defaults,
    )


def create_delivered_winner(
    *,
    draw,
    **overrides,
):

    now = timezone.now()

    defaults = {
        "status": Winner.Status.DELIVERED,
        "is_published": True,
        "published_at": now,
        "delivered_at": now,
    }

    defaults.update(overrides)

    return create_winner(
        draw=draw,
        **defaults,
    )


def create_disqualified_winner(
    *,
    draw,
    **overrides,
):

    defaults = {
        "status": Winner.Status.DISQUALIFIED,
        "is_published": False,
        "published_at": None,
        "delivered_at": None,
    }

    defaults.update(overrides)

    return create_winner(
        draw=draw,
        **defaults,
    )


# =========================================================
# NOTIFICATION JOBS
# =========================================================

def create_notification_job(
    *,
    contest,
    job_type=ContestNotificationJob.JobType.CLOSURE,
    **overrides,
):

    defaults = {
        "contest": contest,
        "job_type": job_type,
        "status": ContestNotificationJob.Status.PENDING,
    }

    defaults.update(overrides)

    return ContestNotificationJob.objects.create(
        **defaults,
    )


def create_completed_notification_job(
    *,
    contest,
    job_type=ContestNotificationJob.JobType.CLOSURE,
    **overrides,
):

    now = timezone.now()

    defaults = {
        "status": ContestNotificationJob.Status.COMPLETED,
        "started_at": now - timedelta(seconds=10),
        "completed_at": now,
        "attempts": 1,
    }

    defaults.update(overrides)

    return create_notification_job(
        contest=contest,
        job_type=job_type,
        **defaults,
    )