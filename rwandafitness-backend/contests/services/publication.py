from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contests.models import Contest, Language, Sponsor


REQUIRED_LANGUAGES = {
    Language.ENGLISH,
    Language.KINYARWANDA,
}


# =========================================================
# TRANSLATION VALIDATION
# =========================================================

def _validate_translations(instance, label, required_fields):
    errors = []

    translations = {
        translation.language: translation
        for translation in instance.translations.all()
    }

    for language in sorted(REQUIRED_LANGUAGES):

        translation = translations.get(language)

        if translation is None:
            errors.append(
                f"{label}: missing '{language}' translation."
            )
            continue

        for field in required_fields:

            value = getattr(translation, field, "")

            if not str(value or "").strip():
                errors.append(
                    f"{label}: '{field}' is required "
                    f"in '{language}'."
                )

    return errors


# =========================================================
# CONTEST VALIDATION
# =========================================================

def validate_contest_for_publication(contest: Contest) -> None:

    errors = []
    now = timezone.now()

    # -----------------------------------------------------
    # STATUS
    # -----------------------------------------------------

    if contest.status != Contest.Status.DRAFT:
        errors.append(
            "Only draft contests can be published."
        )

    if contest.contest_type != Contest.ContestType.QUIZ:
        errors.append(
            "Only quiz contests are supported "
            "by the current publication service."
        )

    if not contest.title.strip():
        errors.append("Contest title is required.")

    if not contest.slug:
        errors.append("Contest slug is required.")

    # -----------------------------------------------------
    # SCHEDULE
    # -----------------------------------------------------

    if not contest.starts_at or not contest.ends_at:

        errors.append(
            "Start and end dates are required."
        )

    else:

        if contest.ends_at <= contest.starts_at:
            errors.append(
                "The end date must be after the start date."
            )

        if contest.ends_at <= now:
            errors.append(
                "An expired contest cannot be published."
            )

    if not contest.draw_at:

        errors.append(
            "A draw date is required."
        )

    elif (
        contest.ends_at
        and contest.draw_at < contest.ends_at
    ):

        errors.append(
            "The draw date must be on or after "
            "the contest end date."
        )

    # -----------------------------------------------------
    # SCORING
    # -----------------------------------------------------

    if not 0 <= contest.minimum_score_percentage <= 100:
        errors.append(
            "Minimum score percentage must be "
            "between 0 and 100."
        )

    # -----------------------------------------------------
    # CONTEST TRANSLATIONS
    # -----------------------------------------------------

    errors.extend(
        _validate_translations(
            contest,
            "Contest",
            required_fields=(
                "title",
                "excerpt",
                "description",
                "rules",
            ),
        )
    )

    # -----------------------------------------------------
    # SPONSORS
    # -----------------------------------------------------

    sponsorships = list(
        contest.contest_sponsors.select_related(
            "sponsor"
        )
    )

    if not sponsorships:

        errors.append(
            "At least one sponsor is required."
        )

    sponsor_ids = {
        sponsorship.sponsor_id
        for sponsorship in sponsorships
    }

    for sponsorship in sponsorships:

        if not sponsorship.sponsor.is_active:
            errors.append(
                f"Sponsor '{sponsorship.sponsor.name}' "
                "is inactive."
            )

    # -----------------------------------------------------
    # PRIZES
    # -----------------------------------------------------

    prizes = list(
        contest.prizes.prefetch_related(
            "translations"
        )
    )

    if not prizes:

        errors.append(
            "At least one prize is required."
        )

    for prize in prizes:

        label = f"Prize '{prize.name}'"

        if not prize.name.strip():
            errors.append(
                f"{label}: name is required."
            )

        if prize.quantity < 1:
            errors.append(
                f"{label}: quantity must be at least 1."
            )

        if (
            prize.sponsor_id
            and prize.sponsor_id not in sponsor_ids
        ):
            errors.append(
                f"{label}: its sponsor must be "
                "associated with the contest."
            )

        errors.extend(
            _validate_translations(
                prize,
                label,
                required_fields=("name",),
            )
        )

    # -----------------------------------------------------
    # QUESTIONS
    # -----------------------------------------------------

    questions = list(
        contest.questions.prefetch_related(
            "translations",
            "choices__translations",
        )
    )

    if not questions:

        errors.append(
            "At least one question is required."
        )

    question_orders = set()
    maximum_score = 0

    for question in questions:

        label = f"Question #{question.display_order}"

        if not question.text.strip():
            errors.append(
                f"{label}: question text is required."
            )

        if question.points < 1:
            errors.append(
                f"{label}: points must be greater than zero."
            )

        maximum_score += question.points

        if question.display_order in question_orders:
            errors.append(
                f"{label}: duplicate display order."
            )

        question_orders.add(
            question.display_order
        )

        errors.extend(
            _validate_translations(
                question,
                label,
                required_fields=("text",),
            )
        )

        # -------------------------------------------------
        # CHOICES
        # -------------------------------------------------

        choices = list(
            question.choices.all()
        )

        if len(choices) < 2:

            errors.append(
                f"{label}: at least two choices "
                "are required."
            )

        correct_count = sum(
            1
            for choice in choices
            if choice.is_correct
        )

        if correct_count != 1:

            errors.append(
                f"{label}: exactly one correct "
                "answer is required."
            )

        choice_orders = set()
        choice_texts = set()

        for choice in choices:

            choice_label = (
                f"{label}, choice #{choice.display_order}"
            )

            normalized_text = (
                choice.text.strip().casefold()
            )

            if not normalized_text:

                errors.append(
                    f"{choice_label}: text is required."
                )

            elif normalized_text in choice_texts:

                errors.append(
                    f"{choice_label}: duplicate answer text."
                )

            choice_texts.add(normalized_text)

            if choice.display_order in choice_orders:

                errors.append(
                    f"{choice_label}: duplicate display order."
                )

            choice_orders.add(
                choice.display_order
            )

            errors.extend(
                _validate_translations(
                    choice,
                    choice_label,
                    required_fields=("text",),
                )
            )

    if maximum_score <= 0:

        errors.append(
            "The contest maximum score must "
            "be greater than zero."
        )

    # -----------------------------------------------------
    # FINAL VALIDATION
    # -----------------------------------------------------

    if errors:
        raise ValidationError(errors)


# =========================================================
# PUBLISH CONTEST
# =========================================================

@transaction.atomic
def publish_contest(contest_id: int) -> Contest:

    try:
        contest = Contest.objects.select_for_update().get(
            pk=contest_id,
        )

    except Contest.DoesNotExist as exc:
        raise ValidationError(
            "Contest not found.",
            code="contest_not_found",
        ) from exc

    # -----------------------------------------------------
    # LOCK ASSOCIATED SPONSORS
    # -----------------------------------------------------

    sponsor_ids = list(
        contest.contest_sponsors.values_list(
            "sponsor_id",
            flat=True,
        )
    )

    list(
        Sponsor.objects.select_for_update()
        .filter(pk__in=sponsor_ids)
        .order_by("pk")
    )

    # -----------------------------------------------------
    # VALIDATE CONTEST
    # -----------------------------------------------------

    validate_contest_for_publication(contest)

    # -----------------------------------------------------
    # PUBLISH
    # -----------------------------------------------------

    contest.status = Contest.Status.PUBLISHED

    contest.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    return contest