from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)
from django.db import models
from django.db.models import Q, F
from django.utils import timezone


# =========================================================
# COMMON MODELS
# =========================================================

class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Language(models.TextChoices):
    ENGLISH = "en", "English"
    KINYARWANDA = "rw", "Kinyarwanda"


# =========================================================
# SPONSORS
# =========================================================

class Sponsor(TimeStampedModel):

    class SponsorType(models.TextChoices):
        GYM = "gym", "Gym / Fitness Centre"
        COACH = "coach", "Fitness Coach"
        BUSINESS = "business", "Business"
        BRAND = "brand", "Brand"
        ORGANIZATION = "organization", "Organization"
        OTHER = "other", "Other"

    name = models.CharField(max_length=255)

    slug = models.SlugField(
        max_length=255,
        unique=True,
    )

    sponsor_type = models.CharField(
        max_length=20,
        choices=SponsorType.choices,
        default=SponsorType.BUSINESS,
        db_index=True,
    )

    gym = models.OneToOneField(
        "gyms.Gym",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sponsor_profile",
    )

    coach = models.OneToOneField(
        "coaches.CoachProfile",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sponsor_profile",
    )

    logo = models.ImageField(
        upload_to="contests/sponsors/",
        blank=True,
        null=True,
    )

    description = models.TextField(blank=True)

    website = models.URLField(blank=True)

    email = models.EmailField(blank=True)

    phone = models.CharField(
        max_length=30,
        blank=True,
    )

    contact_person = models.CharField(
        max_length=200,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
        db_index=True,
    )

    class Meta:
        ordering = ["name"]

        indexes = [
            models.Index(
                fields=["sponsor_type", "is_active"],
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(gym__isnull=True)
                    | Q(coach__isnull=True)
                ),
                name="sponsor_single_linked_profile",
            ),
            models.CheckConstraint(
                condition=(
                    Q(gym__isnull=True)
                    | Q(sponsor_type="gym")
                ),
                name="sponsor_valid_gym_type",
            ),
            models.CheckConstraint(
                condition=(
                    Q(coach__isnull=True)
                    | Q(sponsor_type="coach")
                ),
                name="sponsor_valid_coach_type",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.gym_id and self.coach_id:
            errors["coach"] = (
                "A sponsor cannot be linked to both "
                "a gym and a coach."
            )

        if (
            self.gym_id
            and self.sponsor_type != self.SponsorType.GYM
        ):
            errors["sponsor_type"] = (
                "A sponsor linked to a gym must "
                "have the Gym sponsor type."
            )

        if (
            self.coach_id
            and self.sponsor_type != self.SponsorType.COACH
        ):
            errors["sponsor_type"] = (
                "A sponsor linked to a coach must "
                "have the Coach sponsor type."
            )

        if errors:
            raise ValidationError(errors)

    @property
    def has_linked_profile(self):
        return bool(self.gym_id or self.coach_id)

    @property
    def is_external(self):
        return not self.has_linked_profile

    @property
    def linked_profile_type(self):
        if self.gym_id:
            return "gym"

        if self.coach_id:
            return "coach"

        return None

    @property
    def display_name(self):
        if self.gym_id:
            return self.gym.name

        if self.coach_id:
            return self.coach.user.full_name or self.name

        return self.name

    @property
    def display_image(self):
        if self.logo:
            return self.logo

        if self.gym_id and self.gym.cover_image:
            return self.gym.cover_image

        if self.coach_id and self.coach.photo:
            return self.coach.photo

        return None

    @property
    def display_website(self):
        if self.website:
            return self.website

        if self.gym_id:
            return self.gym.website

        return ""

    @property
    def display_city(self):
        if self.gym_id:
            return self.gym.city

        if self.coach_id:
            return self.coach.city

        return ""

    @property
    def gym_slug(self):
        if self.gym_id:
            return self.gym.slug

        return None

    def __str__(self):
        return self.name


# =========================================================
# CONTESTS
# =========================================================

class Contest(TimeStampedModel):

    class ContestType(models.TextChoices):
        QUIZ = "quiz", "Quiz"
        GIVEAWAY = "giveaway", "Giveaway"
        CHALLENGE = "challenge", "Challenge"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"
        COMPLETED = "completed", "Completed"
        CANCELED = "canceled", "Canceled"

    title = models.CharField(max_length=255)

    slug = models.SlugField(
        max_length=255,
        unique=True,
    )

    contest_type = models.CharField(
        max_length=20,
        choices=ContestType.choices,
        default=ContestType.QUIZ,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    cover_image = models.ImageField(
        upload_to="contests/covers/",
        blank=True,
        null=True,
    )

    starts_at = models.DateTimeField()

    ends_at = models.DateTimeField()

    draw_at = models.DateTimeField(
        blank=True,
        null=True,
    )

    results_finalized_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    results_finalized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="finalized_contests",
    )

    canceled_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    canceled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="canceled_contests",
    )

    cancellation_reason = models.CharField(
        max_length=2000,
        blank=True,
        default="",
        editable=False,
    )

    minimum_score_percentage = models.PositiveSmallIntegerField(
        default=100,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    sponsors = models.ManyToManyField(
        Sponsor,
        through="ContestSponsor",
        related_name="contests",
        blank=True,
    )

    is_featured = models.BooleanField(default=False)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_contests",
    )

    class Meta:
        ordering = ["-starts_at"]

        permissions = [
            ("cancel_contest", "Can cancel contest"),
        ]

        indexes = [
            models.Index(
                fields=["status", "starts_at", "ends_at"],
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(results_finalized_at__isnull=True)
                    | Q(
                        status="completed",
                        results_finalized_at__gte=F("ends_at"),
                    )
                ),
                name="contest_valid_results_finalization",
            ),
            models.CheckConstraint(
                condition=(
                    Q(results_finalized_by__isnull=True)
                    | Q(results_finalized_at__isnull=False)
                ),
                name="contest_valid_finalization_operator",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        canceled_at__isnull=True,
                        canceled_by__isnull=True,
                        cancellation_reason="",
                    )
                    | (
                        Q(status="canceled", canceled_at__isnull=False)
                        & ~Q(cancellation_reason="")
                    )
                ),
                name="contest_valid_cancellation_metadata",
            ),
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")),
                name="contest_valid_period",
            ),
            models.CheckConstraint(
                condition=(
                    Q(draw_at__isnull=True)
                    | Q(draw_at__gte=F("ends_at"))
                ),
                name="contest_valid_draw_date",
            ),
            models.CheckConstraint(
                condition=Q(
                    minimum_score_percentage__gte=0,
                    minimum_score_percentage__lte=100,
                ),
                name="contest_valid_minimum_score",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.starts_at and self.ends_at:
            if self.ends_at <= self.starts_at:
                errors["ends_at"] = (
                    "End date must be after start date."
                )

        if self.draw_at and self.ends_at:
            if self.draw_at < self.ends_at:
                errors["draw_at"] = (
                    "Draw date cannot precede the end date."
                )

        if errors:
            raise ValidationError(errors)

    @property
    def results_are_finalized(self):
        return (
            self.status == self.Status.COMPLETED
            and self.results_finalized_at is not None
            and self.ends_at <= self.results_finalized_at <= timezone.now()
        )

    @property
    def is_open(self):
        now = timezone.now()

        return (
            self.status == self.Status.PUBLISHED
            and self.starts_at <= now < self.ends_at
        )

    @property
    def is_upcoming(self):
        return (
            self.status == self.Status.PUBLISHED
            and timezone.now() < self.starts_at
        )

    @property
    def has_ended(self):
        return timezone.now() >= self.ends_at

    def __str__(self):
        return self.title


# =========================================================
# CONTEST TRANSLATIONS
# =========================================================

class ContestTranslation(TimeStampedModel):

    contest = models.ForeignKey(
        Contest,
        on_delete=models.CASCADE,
        related_name="translations",
    )

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
    )

    title = models.CharField(max_length=255)

    excerpt = models.TextField(blank=True)

    description = models.TextField()

    rules = models.TextField(blank=True)

    class Meta:
        ordering = ["contest", "language"]

        constraints = [
            models.UniqueConstraint(
                fields=["contest", "language"],
                name="unique_contest_translation",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.language})"


# =========================================================
# CONTEST SPONSORS
# =========================================================

class ContestSponsor(TimeStampedModel):

    class SponsorRole(models.TextChoices):
        MAIN = "main", "Main Sponsor"
        PARTNER = "partner", "Partner"
        PRIZE = "prize", "Prize Sponsor"

    contest = models.ForeignKey(
        Contest,
        on_delete=models.CASCADE,
        related_name="contest_sponsors",
    )

    sponsor = models.ForeignKey(
        Sponsor,
        on_delete=models.PROTECT,
        related_name="contest_sponsorships",
    )

    role = models.CharField(
        max_length=20,
        choices=SponsorRole.choices,
        default=SponsorRole.PARTNER,
    )

    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["contest", "sponsor"],
                name="unique_contest_sponsor",
            ),
        ]

    def __str__(self):
        return f"{self.contest} - {self.sponsor}"


# =========================================================
# PRIZES
# =========================================================

class Prize(TimeStampedModel):

    contest = models.ForeignKey(
        Contest,
        on_delete=models.CASCADE,
        related_name="prizes",
    )

    sponsor = models.ForeignKey(
        Sponsor,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="prizes",
    )

    name = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    image = models.ImageField(
        upload_to="contests/prizes/",
        blank=True,
        null=True,
    )

    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )

    estimated_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Estimated value per prize in RWF.",
    )

    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]

        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="prize_positive_quantity",
            ),
            models.CheckConstraint(
                condition=(
                    Q(estimated_value__isnull=True)
                    | Q(estimated_value__gte=0)
                ),
                name="prize_non_negative_value",
            ),
        ]

    def __str__(self):
        return self.name


class PrizeTranslation(TimeStampedModel):

    prize = models.ForeignKey(
        Prize,
        on_delete=models.CASCADE,
        related_name="translations",
    )

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
    )

    name = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["prize", "language"],
                name="unique_prize_translation",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.language})"


# =========================================================
# QUESTIONS
# =========================================================

class Question(TimeStampedModel):

    contest = models.ForeignKey(
        Contest,
        on_delete=models.CASCADE,
        related_name="questions",
    )

    text = models.TextField()

    explanation = models.TextField(blank=True)

    image = models.ImageField(
        upload_to="contests/questions/",
        blank=True,
        null=True,
    )

    points = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )

    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]

        constraints = [
            models.CheckConstraint(
                condition=Q(points__gte=1),
                name="question_positive_points",
            ),
        ]

    def __str__(self):
        return self.text[:80]


class QuestionTranslation(TimeStampedModel):

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="translations",
    )

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
    )

    text = models.TextField()

    explanation = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["question", "language"],
                name="unique_question_translation",
            ),
        ]

    def __str__(self):
        return f"{self.text[:60]} ({self.language})"


# =========================================================
# ANSWER CHOICES
# =========================================================

class Choice(TimeStampedModel):

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="choices",
    )

    text = models.CharField(max_length=500)

    is_correct = models.BooleanField(default=False)

    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["question"],
                condition=Q(is_correct=True),
                name="unique_correct_choice_per_question",
            ),
        ]

    def __str__(self):
        return self.text


class ChoiceTranslation(TimeStampedModel):

    choice = models.ForeignKey(
        Choice,
        on_delete=models.CASCADE,
        related_name="translations",
    )

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
    )

    text = models.CharField(max_length=500)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["choice", "language"],
                name="unique_choice_translation",
            ),
        ]

    def __str__(self):
        return f"{self.text} ({self.language})"


# =========================================================
# PARTICIPATIONS
# =========================================================

class Participation(TimeStampedModel):

    contest = models.ForeignKey(
        Contest,
        on_delete=models.PROTECT,
        related_name="participations",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="contest_participations",
    )

    score = models.PositiveIntegerField(default=0)

    maximum_score = models.PositiveIntegerField(default=0)

    score_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[
            MinValueValidator(Decimal("0")),
            MaxValueValidator(Decimal("100")),
        ],
    )

    is_eligible = models.BooleanField(
        default=False,
        db_index=True,
    )

    accepted_rules = models.BooleanField(default=False)

    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["contest", "user"],
                name="unique_user_contest_participation",
            ),
            models.CheckConstraint(
                condition=Q(score__lte=F("maximum_score")),
                name="participation_valid_score",
            ),
            models.CheckConstraint(
                condition=Q(
                    score_percentage__gte=0,
                    score_percentage__lte=100,
                ),
                name="participation_valid_percentage",
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_eligible=False)
                    | Q(accepted_rules=True)
                ),
                name="eligible_participant_accepted_rules",
            ),
        ]

        indexes = [
            models.Index(
                fields=["contest", "is_eligible"],
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.contest}"


# =========================================================
# PARTICIPATION ANSWERS
# =========================================================

class ParticipationAnswer(TimeStampedModel):

    participation = models.ForeignKey(
        Participation,
        on_delete=models.CASCADE,
        related_name="answers",
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.PROTECT,
        related_name="participation_answers",
    )

    selected_choice = models.ForeignKey(
        Choice,
        on_delete=models.PROTECT,
        related_name="participation_answers",
    )

    is_correct = models.BooleanField(default=False)

    points_awarded = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["participation", "question"],
                name="unique_participation_question",
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_correct=True)
                    | Q(points_awarded=0)
                ),
                name="incorrect_answer_zero_points",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.question_id and self.selected_choice_id:
            if self.selected_choice.question_id != self.question_id:
                errors["selected_choice"] = (
                    "This choice does not belong to the question."
                )

        if self.participation_id and self.question_id:
            if self.question.contest_id != self.participation.contest_id:
                errors["question"] = (
                    "This question does not belong to the contest."
                )

        if self.question_id:
            if self.points_awarded > self.question.points:
                errors["points_awarded"] = (
                    "Awarded points exceed the question points."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.participation_id} - {self.question_id}"


# =========================================================
# CONTEST DRAWS
# =========================================================

class ContestDraw(TimeStampedModel):

    contest = models.ForeignKey(
        Contest,
        on_delete=models.PROTECT,
        related_name="draws",
    )

    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="performed_contest_draws",
    )

    eligible_participants_count = models.PositiveIntegerField(
        default=0,
    )

    winners_count = models.PositiveIntegerField(default=0)

    performed_at = models.DateTimeField(auto_now_add=True)

    notes = models.TextField(blank=True)

    audit_data = models.JSONField(
        default=dict,
        blank=True,
    )

    class Meta:
        ordering = ["-performed_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(
                    winners_count__lte=F(
                        "eligible_participants_count"
                    )
                ),
                name="draw_valid_winners_count",
            ),
        ]

    def __str__(self):
        return f"Draw #{self.pk} - {self.contest}"


# =========================================================
# WINNERS
# =========================================================

class Winner(TimeStampedModel):

    class Status(models.TextChoices):
        SELECTED = "selected", "Selected"
        CONTACTED = "contacted", "Contacted"
        CONFIRMED = "confirmed", "Confirmed"
        DELIVERED = "delivered", "Prize Delivered"
        DISQUALIFIED = "disqualified", "Disqualified"

    draw = models.ForeignKey(
        ContestDraw,
        on_delete=models.PROTECT,
        related_name="winners",
    )

    participation = models.ForeignKey(
        Participation,
        on_delete=models.PROTECT,
        related_name="winner_records",
    )

    prize = models.ForeignKey(
        Prize,
        on_delete=models.PROTECT,
        related_name="winners",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SELECTED,
    )

    is_published = models.BooleanField(default=False)

    published_at = models.DateTimeField(
        blank=True,
        null=True,
    )

    delivered_at = models.DateTimeField(
        blank=True,
        null=True,
    )

    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["participation"],
                condition=~Q(status="disqualified"),
                name="unique_active_winner_per_participation",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.draw_id and self.participation_id:
            if self.draw.contest_id != self.participation.contest_id:
                errors["participation"] = (
                    "Participation does not belong to this contest."
                )

            elif not self.participation.is_eligible:
                errors["participation"] = (
                    "Participant is not eligible."
                )

        if self.draw_id and self.prize_id:
            if self.draw.contest_id != self.prize.contest_id:
                errors["prize"] = (
                    "Prize does not belong to this contest."
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.participation.user} - {self.prize}"


# =========================================================
# MARKETING ANALYTICS
# =========================================================

class ContestEvent(models.Model):

    class EventType(models.TextChoices):
        VIEW = "view", "Contest View"
        START = "start", "Quiz Started"
        SUBMIT = "submit", "Participation Submitted"
        SHARE = "share", "Contest Shared"
        SPONSOR_CLICK = "sponsor_click", "Sponsor Click"
        GYM_PROFILE_CLICK = "gym_profile_click", "Gym Profile Click"
        COACH_PROFILE_CLICK = "coach_profile_click", "Coach Profile Click"

    contest = models.ForeignKey(
        Contest,
        on_delete=models.CASCADE,
        related_name="events",
    )

    event_type = models.CharField(
        max_length=30,
        choices=EventType.choices,
        db_index=True,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="contest_events",
    )

    sponsor = models.ForeignKey(
        Sponsor,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="contest_events",
    )

    session_key = models.CharField(
        max_length=64,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["contest", "event_type", "created_at"],
            ),
            models.Index(
                fields=["sponsor", "event_type", "created_at"],
            ),
        ]

    def __str__(self):
        return f"{self.contest} - {self.event_type}"

# =========================================================
# CONTEST NOTIFICATION JOBS
# =========================================================

class ContestNotificationJob(TimeStampedModel):

    class JobType(models.TextChoices):
        CLOSURE = "closure", "Contest Closure"
        RESULTS = "results", "Official Results"
        CANCELLATION = "cancellation", "Contest Cancellation"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELED = "canceled", "Canceled"

    contest = models.ForeignKey(
        Contest,
        on_delete=models.PROTECT,
        related_name="notification_jobs",
    )

    job_type = models.CharField(max_length=20, choices=JobType.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    last_participation_id = models.PositiveBigIntegerField(default=0)
    processed_count = models.PositiveBigIntegerField(default=0)
    created_count = models.PositiveBigIntegerField(default=0)
    existing_count = models.PositiveBigIntegerField(default=0)
    skipped_count = models.PositiveBigIntegerField(default=0)

    attempts = models.PositiveIntegerField(default=0)
    consecutive_failures = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [
            models.Index(
                fields=["status", "next_attempt_at"],
                name="contest_job_dispatch_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["contest", "job_type"],
                name="unique_contest_notification_job",
            ),
            models.CheckConstraint(
                condition=Q(job_type__in=["closure", "results", "cancellation"]),
                name="contest_job_valid_type",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["pending", "processing", "completed", "failed", "canceled"]),
                name="contest_job_valid_status",
            ),
            models.CheckConstraint(
                condition=Q(processed_count=F("created_count") + F("existing_count") + F("skipped_count")),
                name="contest_job_valid_counts",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="completed", completed_at__isnull=False, started_at__isnull=False)
                    | (~Q(status="completed") & Q(completed_at__isnull=True))
                ),
                name="contest_job_valid_completion",
            ),
            models.CheckConstraint(
                condition=~Q(status="processing") | Q(started_at__isnull=False),
                name="contest_job_valid_processing",
            ),
            models.CheckConstraint(
                condition=Q(consecutive_failures__lte=F("attempts")),
                name="contest_job_valid_attempts",
            ),
        ]

    def __str__(self):
        return f"{self.contest} - {self.get_job_type_display()} ({self.status})"
    

# =========================================================
# CONTEST RECONCILIATION CURSORS
# =========================================================

class ContestReconciliationCursor(TimeStampedModel):

    class Scope(models.TextChoices):

        CONTEST_CLOSURE = (
            "contest_closure",
            "Automatic Contest Closure",
        )

        CLOSURE_JOBS = (
            "closure_jobs",
            "Missing Closure Jobs",
        )

        RESULTS_JOBS = (
            "results_jobs",
            "Missing Results Jobs",
        )

        CANCELLATION_JOBS = (
            "cancellation_jobs",
            "Missing Cancellation Jobs",
        )

        PARTICIPATION = (
            "participation",
            "Participation Notifications",
        )

        WINNER_PUBLICATION = (
            "winner_publication",
            "Winner Publication Notifications",
        )

        PRIZE_DELIVERY = (
            "prize_delivery",
            "Prize Delivery Notifications",
        )

        WINNER_DISQUALIFICATION = (
            "winner_disqualification",
            "Winner Disqualification Notifications",
        )

        CLOSURE_NOTIFICATION = (
            "closure_notification",
            "Closure Notifications",
        )

        RESULTS_NOTIFICATION = (
            "results_notification",
            "Results Notifications",
        )

        CANCELLATION_NOTIFICATION = (
            "cancellation_notification",
            "Cancellation Notifications",
        )

        JOB_DISPATCH = (
            "job_dispatch",
            "Notification Job Dispatch",
        )

    scope = models.CharField(
        max_length=40,
        choices=Scope.choices,
        unique=True,
    )

    last_processed_id = models.PositiveBigIntegerField(
        default=0,
    )

    class Meta:

        ordering = ["scope"]

        constraints = [
            models.CheckConstraint(
                condition=Q(
                    scope__in=[
                        "contest_closure",
                        "closure_jobs",
                        "results_jobs",
                        "cancellation_jobs",
                        "participation",
                        "winner_publication",
                        "prize_delivery",
                        "winner_disqualification",
                        "closure_notification",
                        "results_notification",
                        "cancellation_notification",
                        "job_dispatch",
                    ],
                ),
                name="contest_cursor_valid_scope",
            ),
        ]

    def __str__(self):

        return (
            f"{self.get_scope_display()} "
            f"(cursor: {self.last_processed_id})"
        )
    
