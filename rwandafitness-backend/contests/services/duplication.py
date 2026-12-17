from datetime import timedelta
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from contests.models import (
    Contest,
    ContestTranslation,
    ContestSponsor,
    Prize,
    PrizeTranslation,
    Question,
    QuestionTranslation,
    Choice,
    ChoiceTranslation,
)


# =========================================================
# UNIQUE SLUG
# =========================================================

def _generate_unique_slug(title: str) -> str:

    max_length = Contest._meta.get_field("slug").max_length

    base_slug = slugify(title) or "contest"

    while True:

        suffix = f"-copy-{uuid4().hex[:12]}"

        slug = (
            base_slug[:max_length - len(suffix)]
            + suffix
        )

        if not Contest.objects.filter(slug=slug).exists():
            return slug


# =========================================================
# COPY TITLE
# =========================================================

def _copy_title(title: str, suffix: str = " (Copy)") -> str:

    max_length = Contest._meta.get_field("title").max_length

    return (
        title[:max_length - len(suffix)]
        + suffix
    )


# =========================================================
# SCHEDULE
# =========================================================

def _generate_schedule(source: Contest) -> dict:

    duration = source.ends_at - source.starts_at

    if duration <= timedelta(0):

        raise ValidationError(
            "The original contest has an invalid duration."
        )

    starts_at = timezone.now()

    ends_at = starts_at + duration

    draw_at = None

    if source.draw_at:

        draw_delay = (
            source.draw_at - source.ends_at
        )

        if draw_delay < timedelta(0):

            raise ValidationError(
                "The original contest has an invalid draw date."
            )

        draw_at = ends_at + draw_delay

    return {
        "starts_at": starts_at,
        "ends_at": ends_at,
        "draw_at": draw_at,
    }


# =========================================================
# DUPLICATE CONTEST
# =========================================================

@transaction.atomic
def duplicate_contest(
    contest_id: int,
    created_by,
) -> Contest:

    source = (
        Contest.objects
        .select_for_update()
        .get(pk=contest_id)
    )

    schedule = _generate_schedule(source)

    # -----------------------------------------------------
    # CONTEST
    # -----------------------------------------------------

    new_contest = Contest.objects.create(
        title=_copy_title(source.title),
        slug=_generate_unique_slug(source.title),
        contest_type=source.contest_type,
        status=Contest.Status.DRAFT,
        cover_image=source.cover_image.name,
        starts_at=schedule["starts_at"],
        ends_at=schedule["ends_at"],
        draw_at=schedule["draw_at"],
        minimum_score_percentage=(
            source.minimum_score_percentage
        ),
        is_featured=False,
        created_by=created_by,
    )

    # -----------------------------------------------------
    # CONTEST TRANSLATIONS
    # -----------------------------------------------------

    for translation in source.translations.all():

        suffix = (
            " (Kopi)"
            if translation.language == "rw"
            else " (Copy)"
        )

        ContestTranslation.objects.create(
            contest=new_contest,
            language=translation.language,
            title=_copy_title(
                translation.title,
                suffix=suffix,
            ),
            excerpt=translation.excerpt,
            description=translation.description,
            rules=translation.rules,
        )

    # -----------------------------------------------------
    # SPONSORS
    # -----------------------------------------------------

    for sponsorship in source.contest_sponsors.all():

        ContestSponsor.objects.create(
            contest=new_contest,
            sponsor_id=sponsorship.sponsor_id,
            role=sponsorship.role,
            display_order=sponsorship.display_order,
        )

    # -----------------------------------------------------
    # PRIZES
    # -----------------------------------------------------

    prizes = source.prizes.prefetch_related(
        "translations"
    )

    for prize in prizes:

        new_prize = Prize.objects.create(
            contest=new_contest,
            sponsor_id=prize.sponsor_id,
            name=prize.name,
            description=prize.description,
            image=prize.image.name,
            quantity=prize.quantity,
            estimated_value=prize.estimated_value,
            display_order=prize.display_order,
        )

        # Prize translations

        for translation in prize.translations.all():

            PrizeTranslation.objects.create(
                prize=new_prize,
                language=translation.language,
                name=translation.name,
                description=translation.description,
            )

    # -----------------------------------------------------
    # QUESTIONS
    # -----------------------------------------------------

    questions = source.questions.prefetch_related(
        "translations",
        "choices__translations",
    )

    for question in questions:

        new_question = Question.objects.create(
            contest=new_contest,
            text=question.text,
            explanation=question.explanation,
            image=question.image.name,
            points=question.points,
            display_order=question.display_order,
        )

        # Question translations

        for translation in question.translations.all():

            QuestionTranslation.objects.create(
                question=new_question,
                language=translation.language,
                text=translation.text,
                explanation=translation.explanation,
            )

        # -------------------------------------------------
        # CHOICES
        # -------------------------------------------------

        for choice in question.choices.all():

            new_choice = Choice.objects.create(
                question=new_question,
                text=choice.text,
                is_correct=choice.is_correct,
                display_order=choice.display_order,
            )

            # Choice translations

            for translation in choice.translations.all():

                ChoiceTranslation.objects.create(
                    choice=new_choice,
                    language=translation.language,
                    text=translation.text,
                )

    # -----------------------------------------------------
    # RETURN NEW CONTEST
    # -----------------------------------------------------

    return new_contest