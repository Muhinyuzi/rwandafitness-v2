from django.utils import timezone

from rest_framework import serializers

from drf_spectacular.utils import extend_schema_field

from .models import (
    Contest,
    ContestSponsor,
    ContestEvent,
    Sponsor,
    Prize,
    Question,
    Choice,
    Participation,
    Winner,
)


# =========================================================
# TRANSLATION HELPERS
# =========================================================

class TranslationMixin:

    def get_language(self) -> str:

        language = self.context.get("language")

        if not language:

            request = self.context.get("request")

            if request:
                language = request.query_params.get(
                    "lang",
                    "en",
                )

        if language not in ("en", "rw"):
            language = "en"

        return language

    def get_translation(self, obj):

        translations = {
            translation.language: translation
            for translation in obj.translations.all()
        }

        return (
            translations.get(self.get_language())
            or translations.get("en")
        )

    def get_translated_field(
        self,
        obj,
        field: str,
        default: str = "",
    ) -> str:

        translation = self.get_translation(obj)

        if translation:

            value = getattr(
                translation,
                field,
                None,
            )

            if value:
                return value

        return getattr(obj, field, default) or default

    def get_image_url(self, image) -> str | None:

        if not image:
            return None

        url = image.url

        request = self.context.get("request")

        if request:
            return request.build_absolute_uri(url)

        return url


# =========================================================
# SPONSOR
# =========================================================

class SponsorSerializer(
    TranslationMixin,
    serializers.ModelSerializer,
):

    name = serializers.SerializerMethodField()
    logo = serializers.SerializerMethodField()
    website = serializers.SerializerMethodField()
    city = serializers.SerializerMethodField()

    gym_slug = serializers.SerializerMethodField()

    coach_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    class Meta:

        model = Sponsor

        fields = (
            "id",
            "name",
            "slug",
            "sponsor_type",
            "logo",
            "description",
            "website",
            "city",
            "gym_slug",
            "coach_id",
        )

    def get_name(self, obj) -> str:

        return obj.display_name

    @extend_schema_field(
        serializers.URLField(allow_null=True)
    )
    def get_logo(self, obj) -> str | None:

        return self.get_image_url(
            obj.display_image
        )

    def get_website(self, obj) -> str:

        return obj.display_website or ""

    def get_city(self, obj) -> str:

        return obj.display_city or ""

    def get_gym_slug(self, obj) -> str | None:

        if obj.gym_id:
            return obj.gym.slug

        return None


# =========================================================
# CONTEST SPONSOR
# =========================================================

class ContestSponsorSerializer(
    serializers.ModelSerializer
):

    sponsor = SponsorSerializer(
        read_only=True,
    )

    class Meta:

        model = ContestSponsor

        fields = (
            "id",
            "role",
            "display_order",
            "sponsor",
        )


# =========================================================
# PRIZE
# =========================================================

class PrizeSerializer(
    TranslationMixin,
    serializers.ModelSerializer,
):

    name = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()

    sponsor = SponsorSerializer(
        read_only=True,
        allow_null=True,
    )

    class Meta:

        model = Prize

        fields = (
            "id",
            "name",
            "description",
            "image",
            "quantity",
            "estimated_value",
            "display_order",
            "sponsor",
        )

    def get_name(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "name",
        )

    def get_description(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "description",
        )

    @extend_schema_field(
        serializers.URLField(allow_null=True)
    )
    def get_image(self, obj) -> str | None:

        return self.get_image_url(
            obj.image
        )


# =========================================================
# PUBLIC CHOICE
# =========================================================

class ChoiceSerializer(
    TranslationMixin,
    serializers.ModelSerializer,
):

    text = serializers.SerializerMethodField()

    class Meta:

        model = Choice

        fields = (
            "id",
            "text",
            "display_order",
        )

    def get_text(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "text",
        )


# =========================================================
# PUBLIC QUESTION
# =========================================================

class QuestionSerializer(
    TranslationMixin,
    serializers.ModelSerializer,
):

    text = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()

    choices = ChoiceSerializer(
        many=True,
        read_only=True,
    )

    class Meta:

        model = Question

        fields = (
            "id",
            "text",
            "image",
            "points",
            "display_order",
            "choices",
        )

    def get_text(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "text",
        )

    @extend_schema_field(
        serializers.URLField(allow_null=True)
    )
    def get_image(self, obj) -> str | None:

        return self.get_image_url(
            obj.image
        )


# =========================================================
# CONTEST LIST
# =========================================================

# =========================================================
# OFFICIAL RESULTS FINALIZATION
# =========================================================

class ResultsFinalizationMixin(serializers.Serializer):

    results_finalized_at = serializers.SerializerMethodField()
    results_are_finalized = serializers.SerializerMethodField()

    def _get_finalization_contest(self, obj):
        return obj.contest if isinstance(obj, Participation) else obj

    def _get_finalization_checked_at(self):
        if self.context.get("results_checked_at") is None:
            self.context["results_checked_at"] = timezone.now()
        return self.context["results_checked_at"]

    def get_results_are_finalized(self, obj) -> bool:
        contest = self._get_finalization_contest(obj)
        now = self._get_finalization_checked_at()
        return (
            contest.status == Contest.Status.COMPLETED
            and now >= contest.ends_at
            and contest.results_finalized_at is not None
            and contest.ends_at <= contest.results_finalized_at <= now
        )

    @extend_schema_field(serializers.DateTimeField(allow_null=True))
    def get_results_finalized_at(self, obj) -> str | None:
        if not self.get_results_are_finalized(obj):
            return None
        contest = self._get_finalization_contest(obj)
        return serializers.DateTimeField().to_representation(
            contest.results_finalized_at
        )


class ContestListSerializer(
    ResultsFinalizationMixin,
    TranslationMixin,
    serializers.ModelSerializer,
):

    title = serializers.SerializerMethodField()
    excerpt = serializers.SerializerMethodField()
    cover_image = serializers.SerializerMethodField()

    is_open = serializers.BooleanField(
        read_only=True,
    )

    questions_count = serializers.SerializerMethodField()
    prizes_count = serializers.SerializerMethodField()
    maximum_score = serializers.SerializerMethodField()

    sponsors = ContestSponsorSerializer(
        source="contest_sponsors",
        many=True,
        read_only=True,
    )

    prizes = PrizeSerializer(
        many=True,
        read_only=True,
    )

    class Meta:

        model = Contest

        fields = (
            "id",
            "title",
            "slug",
            "excerpt",
            "contest_type",
            "status",
            "cover_image",
            "starts_at",
            "ends_at",
            "draw_at",
            "results_finalized_at",
            "results_are_finalized",
            "is_open",
            "is_featured",
            "minimum_score_percentage",
            "questions_count",
            "prizes_count",
            "maximum_score",
            "sponsors",
            "prizes",
        )

    def get_title(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "title",
        )

    def get_excerpt(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "excerpt",
        )

    @extend_schema_field(
        serializers.URLField(allow_null=True)
    )
    def get_cover_image(self, obj) -> str | None:

        return self.get_image_url(
            obj.cover_image
        )

    def get_questions_count(self, obj) -> int:

        return obj.questions.count()

    def get_prizes_count(self, obj) -> int:

        return sum(
            prize.quantity
            for prize in obj.prizes.all()
        )

    def get_maximum_score(self, obj) -> int:

        return sum(
            question.points
            for question in obj.questions.all()
        )


# =========================================================
# CONTEST DETAIL
# =========================================================

class ContestDetailSerializer(
    ContestListSerializer
):

    description = serializers.SerializerMethodField()
    rules = serializers.SerializerMethodField()

    questions = serializers.SerializerMethodField()

    class Meta(ContestListSerializer.Meta):

        fields = (
            ContestListSerializer.Meta.fields
            + (
                "description",
                "rules",
                "questions",
            )
        )

    @extend_schema_field(QuestionSerializer(many=True))
    def get_questions(self, obj) -> list:
        if not obj.is_open:
            return []

        return QuestionSerializer(
            obj.questions.all(),
            many=True,
            context=self.context,
        ).data

    def get_description(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "description",
        )

    def get_rules(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "rules",
        )


# =========================================================
# CONTEST ANSWER INPUT
# =========================================================

# =========================================================
# STRICT API INPUT
# =========================================================

class StrictIntegerField(serializers.IntegerField):
    def to_internal_value(self, data):
        if type(data) is not int:
            self.fail("invalid")
        return super().to_internal_value(data)


class StrictBooleanField(serializers.BooleanField):
    def to_internal_value(self, data):
        if type(data) is not bool:
            self.fail("invalid", input=data)
        return super().to_internal_value(data)


class StrictUUIDField(serializers.UUIDField):
    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid", value=data)
        return super().to_internal_value(data)


class StrictInputSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if type(data) is not dict:
            raise serializers.ValidationError(
                "Expected a JSON object.",
                code="invalid",
            )

        unknown = set(data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({
                field: ["Unknown field."]
                for field in sorted(unknown)
            }, code="unknown_field")

        return super().to_internal_value(data)


class ContestAnswerSerializer(StrictInputSerializer):

    question_id = StrictIntegerField(
        min_value=1,
        required=True,
        help_text="ID of the contest question.",
    )

    choice_id = StrictIntegerField(
        min_value=1,
        required=True,
        help_text="ID of the selected answer choice.",
    )


# =========================================================
# CONTEST SUBMISSION
# =========================================================

class ContestSubmitSerializer(StrictInputSerializer):

    accepted_rules = StrictBooleanField(
        required=True,
        help_text=(
            "The participant must accept the contest rules."
        ),
    )

    answers = ContestAnswerSerializer(
        many=True,
        required=True,
        allow_empty=False,
        help_text=(
            "One selected answer for each contest question."
        ),
    )

    def validate_accepted_rules(
        self,
        value: bool,
    ) -> bool:

        if value is not True:

            raise serializers.ValidationError(
                "You must accept the contest rules.",
                code="rules_not_accepted",
            )

        return value

    def validate_answers(
        self,
        value: list,
    ) -> list:

        question_ids = [
            answer["question_id"]
            for answer in value
        ]

        if len(question_ids) != len(set(question_ids)):

            raise serializers.ValidationError(
                "Each question can only be answered once.",
                code="duplicate_question",
            )

        return value

    def get_answers_mapping(self) -> dict[int, int]:

        return {
            answer["question_id"]: answer["choice_id"]
            for answer in self.validated_data["answers"]
        }


# =========================================================
# PARTICIPATION RESULT
# =========================================================

class ParticipationResultSerializer(
    TranslationMixin,
    serializers.ModelSerializer,
):

    contest_slug = serializers.CharField(
        source="contest.slug",
        read_only=True,
    )

    message = serializers.SerializerMethodField()

    class Meta:

        model = Participation

        fields = (
            "id",
            "contest_slug",
            "accepted_rules",
            "submitted_at",
            "message",
        )

        read_only_fields = fields

    def get_message(self, obj) -> str:

        if self.get_language() == "rw":

            return (
                "Kwitabira irushanwa kwawe "
                "kwakiriwe neza."
            )

        return (
            "Your participation has been "
            "successfully submitted."
        )
        
# =========================================================
# PRIVATE WINNER RESULT
# =========================================================

class MyWinnerSerializer(
    serializers.ModelSerializer,
):

    prize = PrizeSerializer(
        read_only=True,
    )

    class Meta:

        model = Winner

        fields = (
            "id",
            "status",
            "is_published",
            "published_at",
            "delivered_at",
            "prize",
        )

        read_only_fields = fields        


# =========================================================
# MY PARTICIPATION
# =========================================================

class MyParticipationSerializer(
    ResultsFinalizationMixin,
    TranslationMixin,
    serializers.ModelSerializer,
):

    contest_id = serializers.IntegerField(
        read_only=True,
    )

    contest_slug = serializers.CharField(
        source="contest.slug",
        read_only=True,
    )

    contest_title = serializers.SerializerMethodField()

    contest_cover_image = serializers.SerializerMethodField()

    contest_status = serializers.ChoiceField(
        source="contest.status",
        choices=Contest.Status.choices,
        read_only=True,
    )

    contest_type = serializers.ChoiceField(
        source="contest.contest_type",
        choices=Contest.ContestType.choices,
        read_only=True,
    )

    starts_at = serializers.DateTimeField(
        source="contest.starts_at",
        read_only=True,
    )

    ends_at = serializers.DateTimeField(
        source="contest.ends_at",
        read_only=True,
    )

    draw_at = serializers.DateTimeField(
        source="contest.draw_at",
        read_only=True,
        allow_null=True,
    )

    results_available = serializers.SerializerMethodField()

    score = serializers.SerializerMethodField()

    score_percentage = serializers.SerializerMethodField()

    is_eligible = serializers.SerializerMethodField()

    draw_completed = serializers.SerializerMethodField()

    has_won = serializers.SerializerMethodField()

    winner = serializers.SerializerMethodField()

    class Meta:

        model = Participation

        fields = (
            "id",
            "contest_id",
            "contest_slug",
            "contest_title",
            "contest_cover_image",
            "contest_status",
            "contest_type",
            "starts_at",
            "ends_at",
            "draw_at",
            "results_finalized_at",
            "results_are_finalized",
            "accepted_rules",
            "submitted_at",
            "results_available",
            "score",
            "maximum_score",
            "score_percentage",
            "is_eligible",
            "draw_completed",
            "has_won",
            "winner",
        )

        read_only_fields = fields

    # -----------------------------------------------------
    # CONTEST INFORMATION
    # -----------------------------------------------------

    def get_contest_title(
        self,
        obj,
    ) -> str:

        return self.get_translated_field(
            obj.contest,
            "title",
        )

    @extend_schema_field(
        serializers.URLField(
            allow_null=True,
        )
    )
    def get_contest_cover_image(
        self,
        obj,
    ) -> str | None:

        return self.get_image_url(
            obj.contest.cover_image,
        )

    # -----------------------------------------------------
    # RESULTS CHECK TIMESTAMP
    # -----------------------------------------------------

    def _get_results_checked_at(self):

        now = self.context.get(
            "results_checked_at",
        )

        if now is None:

            now = timezone.now()

            self.context["results_checked_at"] = now

        return now

    # -----------------------------------------------------
    # RESULTS VISIBILITY
    # -----------------------------------------------------

    def _results_are_available(
        self,
        obj,
    ) -> bool:

        contest = obj.contest

        now = self._get_results_checked_at()

        return (
            contest.status in (
                Contest.Status.CLOSED,
                Contest.Status.COMPLETED,
            )
            and now >= contest.ends_at
        )

    def get_results_available(
        self,
        obj,
    ) -> bool:

        return self._results_are_available(obj)

    # -----------------------------------------------------
    # PROTECTED SCORE
    # -----------------------------------------------------

    @extend_schema_field(
        serializers.IntegerField(
            allow_null=True,
            min_value=0,
        )
    )
    def get_score(
        self,
        obj,
    ) -> int | None:

        if not self._results_are_available(obj):

            return None

        return obj.score

    # -----------------------------------------------------
    # PROTECTED SCORE PERCENTAGE
    # -----------------------------------------------------

    @extend_schema_field(
        serializers.DecimalField(
            max_digits=5,
            decimal_places=2,
            allow_null=True,
            coerce_to_string=True,
        )
    )
    def get_score_percentage(
        self,
        obj,
    ) -> str | None:

        if not self._results_are_available(obj):

            return None

        return format(
            obj.score_percentage,
            ".2f",
        )

    # -----------------------------------------------------
    # PROTECTED ELIGIBILITY
    # -----------------------------------------------------

    @extend_schema_field(
        serializers.BooleanField(
            allow_null=True,
        )
    )
    def get_is_eligible(
        self,
        obj,
    ) -> bool | None:

        if not self._results_are_available(obj):

            return None

        return obj.is_eligible

    # -----------------------------------------------------
    # DRAW COMPLETION
    # -----------------------------------------------------

    def get_draw_completed(
        self,
        obj,
    ) -> bool:

        if not self._results_are_available(obj):

            return False

        if obj.contest.status != Contest.Status.COMPLETED:

            return False

        draw_exists = getattr(
            obj,
            "draw_exists",
            None,
        )

        if draw_exists is not None:

            return bool(draw_exists)

        return obj.contest.draws.exists()

    # -----------------------------------------------------
    # ACTIVE WINNER RECORD
    # -----------------------------------------------------

    def _get_active_winner(
        self,
        obj,
    ) -> Winner | None:

        if not self.get_draw_completed(obj):

            return None

        winner_records = getattr(
            obj,
            "active_winner_records",
            None,
        )

        if winner_records is not None:

            return next(
                iter(winner_records),
                None,
            )

        return (
            obj.winner_records
            .filter(
                draw__contest_id=obj.contest_id,
                prize__contest_id=obj.contest_id,
            )
            .exclude(
                status=Winner.Status.DISQUALIFIED,
            )
            .select_related(
                "prize",
                "prize__sponsor",
                "prize__sponsor__gym",
                "prize__sponsor__coach",
                "prize__sponsor__coach__user",
            )
            .prefetch_related(
                "prize__translations",
            )
            .order_by(
                "-created_at",
                "-id",
            )
            .first()
        )

    # -----------------------------------------------------
    # WINNER VISIBILITY
    # -----------------------------------------------------

    def _winner_is_visible(
        self,
        winner,
        contest,
    ) -> bool:

        if winner is None:
            return False

        now = self._get_results_checked_at()

        if (
            contest.status != Contest.Status.COMPLETED
            or contest.ends_at > now
            or not winner.is_published
            or winner.published_at is None
            or not contest.ends_at <= winner.published_at <= now
        ):
            return False

        if winner.status == Winner.Status.CONFIRMED:
            return True

        if winner.status == Winner.Status.DELIVERED:
            return (
                winner.delivered_at is not None
                and contest.ends_at <= winner.delivered_at <= now
            )

        return False

    # -----------------------------------------------------
    # PERSONAL DRAW RESULT
    # -----------------------------------------------------

    @extend_schema_field(
        serializers.BooleanField(
            allow_null=True,
        )
    )
    def get_has_won(
        self,
        obj,
    ) -> bool | None:

        if not self._results_are_available(obj):
            return None

        if not obj.is_eligible or not obj.accepted_rules:
            return False

        if not self.get_draw_completed(obj):
            return None

        winner = self._get_active_winner(obj)

        if winner is None:
            if self.get_results_are_finalized(obj):
                return False
            return None

        if not self._winner_is_visible(winner, obj.contest):
            return None

        return True

    # -----------------------------------------------------
    # PERSONAL WINNER DETAILS
    # -----------------------------------------------------

    @extend_schema_field(
        MyWinnerSerializer(
            allow_null=True,
        )
    )
    def get_winner(
        self,
        obj,
    ) -> dict | None:

        if not self.get_draw_completed(obj):

            return None

        if not obj.is_eligible or not obj.accepted_rules:

            return None

        winner = self._get_active_winner(obj)

        if not self._winner_is_visible(winner, obj.contest):

            return None

        return MyWinnerSerializer(
            winner,
            context=self.context,
        ).data


# =========================================================
# MY PARTICIPATION STATUS
# =========================================================

class MyParticipationStatusSerializer(
    serializers.Serializer
):

    has_participated = serializers.BooleanField(
        read_only=True,
        help_text=(
            "Whether the authenticated user has already "
            "participated in this contest."
        ),
    )

    participation = MyParticipationSerializer(
        read_only=True,
        allow_null=True,
    )
    
# =========================================================
# PUBLIC WINNER SPONSOR
# =========================================================

class PublicWinnerSponsorSerializer(
    serializers.ModelSerializer,
):

    name = serializers.SerializerMethodField()

    class Meta:

        model = Sponsor

        fields = (
            "id",
            "name",
        )

        read_only_fields = fields

    def get_name(self, obj) -> str:

        return obj.display_name


# =========================================================
# PUBLIC WINNER PRIZE
# =========================================================

class PublicWinnerPrizeSerializer(
    TranslationMixin,
    serializers.ModelSerializer,
):

    name = serializers.SerializerMethodField()

    image = serializers.SerializerMethodField()

    sponsor = PublicWinnerSponsorSerializer(
        read_only=True,
        allow_null=True,
    )

    class Meta:

        model = Prize

        fields = (
            "id",
            "name",
            "image",
            "sponsor",
        )

        read_only_fields = fields

    def get_name(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "name",
        )

    @extend_schema_field(
        serializers.URLField(
            allow_null=True,
        )
    )
    def get_image(self, obj) -> str | None:

        return self.get_image_url(
            obj.image,
        )


# =========================================================
# PUBLIC WINNER
# =========================================================

class PublicWinnerSerializer(
    serializers.ModelSerializer,
):

    winner_name = serializers.SerializerMethodField()

    prize = PublicWinnerPrizeSerializer(
        read_only=True,
    )

    is_delivered = serializers.SerializerMethodField()

    class Meta:

        model = Winner

        fields = (
            "id",
            "winner_name",
            "prize",
            "is_delivered",
            "published_at",
        )

        read_only_fields = fields

    # -----------------------------------------------------
    # PRIVACY-FRIENDLY WINNER NAME
    # -----------------------------------------------------

    def get_winner_name(self, obj) -> str:

        full_name = (
            obj.participation.user.full_name or ""
        ).strip()

        if "@" in full_name:
            return "RwandaFitness"

        name_parts = full_name.split()

        if not name_parts:

            return "RwandaFitness"

        if len(name_parts) == 1:

            return f"{name_parts[0][0].upper()}."

        first_name = name_parts[0]

        last_initial = name_parts[-1][0].upper()

        return f"{first_name} {last_initial}."

    # -----------------------------------------------------
    # PRIZE DELIVERY STATUS
    # -----------------------------------------------------

    def get_is_delivered(self, obj) -> bool:

        return (
            obj.status == Winner.Status.DELIVERED
        )


# =========================================================
# PUBLIC CONTEST WINNERS
# =========================================================

class ContestWinnersSerializer(
    ResultsFinalizationMixin,
    TranslationMixin,
    serializers.ModelSerializer,
):

    contest_slug = serializers.CharField(
        source="slug",
        read_only=True,
    )

    contest_title = serializers.SerializerMethodField()

    contest_status = serializers.ChoiceField(
        source="status",
        choices=Contest.Status.choices,
        read_only=True,
    )

    winners = PublicWinnerSerializer(
        source="public_winners",
        many=True,
        read_only=True,
    )

    class Meta:

        model = Contest

        fields = (
            "contest_slug",
            "contest_title",
            "contest_status",
            "results_finalized_at",
            "results_are_finalized",
            "winners",
        )

        read_only_fields = fields

    def get_contest_title(self, obj) -> str:

        return self.get_translated_field(
            obj,
            "title",
        )    


# =========================================================
# API ERROR RESPONSE
# =========================================================

class ContestErrorSerializer(serializers.Serializer):

    code = serializers.CharField(
        read_only=True,
        help_text="Machine-readable error code.",
    )

    detail = serializers.ListField(
        child=serializers.CharField(),
        read_only=True,
        help_text="List of error messages.",
    )

# =========================================================
# MARKETING EVENT INPUT
# =========================================================

class ContestEventCreateSerializer(StrictInputSerializer):
    event_type = serializers.ChoiceField(choices=[
        ContestEvent.EventType.VIEW,
        ContestEvent.EventType.START,
        ContestEvent.EventType.SHARE,
        ContestEvent.EventType.SPONSOR_CLICK,
    ])
    sponsor_id = StrictIntegerField(min_value=1, required=False, allow_null=True)
    visitor_id = StrictUUIDField(required=False, help_text="Random analytics UUID, never an authentication session key.")

    def validate(self, attrs):
        sponsor_id = attrs.get("sponsor_id")
        if attrs["event_type"] == ContestEvent.EventType.SPONSOR_CLICK:
            if sponsor_id is None:
                raise serializers.ValidationError({"sponsor_id": "A sponsor is required."}, code="sponsor_required")
        elif sponsor_id is not None:
            raise serializers.ValidationError({"sponsor_id": "Only sponsor clicks accept a sponsor."}, code="unexpected_sponsor")
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not getattr(user, "is_authenticated", False) and not attrs.get("visitor_id"):
            raise serializers.ValidationError({"visitor_id": "An anonymous event requires a visitor identifier."}, code="session_required")
        return attrs


class ContestEventResultSerializer(serializers.Serializer):
    event_type = serializers.ChoiceField(choices=ContestEvent.EventType.choices, read_only=True)
    created_at = serializers.DateTimeField(read_only=True)


# =========================================================
# ADMINISTRATIVE STATISTICS (NOT PUBLIC)
# =========================================================

class ContestStatisticsInfoSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    slug = serializers.SlugField(read_only=True)
    status = serializers.ChoiceField(choices=Contest.Status.choices, read_only=True)
    contest_type = serializers.ChoiceField(choices=Contest.ContestType.choices, read_only=True)
    starts_at = serializers.DateTimeField(read_only=True)
    ends_at = serializers.DateTimeField(read_only=True)
    draw_at = serializers.DateTimeField(read_only=True, allow_null=True)


class ContestMarketingStatisticsSerializer(serializers.Serializer):
    total_events = serializers.IntegerField(read_only=True, min_value=0)
    views = serializers.IntegerField(read_only=True, min_value=0)
    unique_viewers = serializers.IntegerField(read_only=True, min_value=0)
    starts = serializers.IntegerField(read_only=True, min_value=0)
    unique_starters = serializers.IntegerField(read_only=True, min_value=0)
    submission_events = serializers.IntegerField(read_only=True, min_value=0)
    shares = serializers.IntegerField(read_only=True, min_value=0)
    sponsor_clicks = serializers.IntegerField(read_only=True, min_value=0)
    unique_sponsor_visitors = serializers.IntegerField(read_only=True, min_value=0)


class ContestParticipationStatisticsSerializer(serializers.Serializer):
    total_participants = serializers.IntegerField(read_only=True, min_value=0)
    eligible_participants = serializers.IntegerField(read_only=True, min_value=0)
    ineligible_participants = serializers.IntegerField(read_only=True, min_value=0)
    perfect_scores = serializers.IntegerField(read_only=True, min_value=0)
    eligibility_rate = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    average_score = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    average_score_percentage = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)


class ContestPrizeStatisticsSerializer(serializers.Serializer):
    prize_types = serializers.IntegerField(read_only=True, min_value=0)
    total_prizes = serializers.IntegerField(read_only=True, min_value=0)
    unvalued_prizes = serializers.IntegerField(read_only=True, min_value=0)
    total_winner_records = serializers.IntegerField(read_only=True, min_value=0)
    active_winners = serializers.IntegerField(read_only=True, min_value=0)
    selected_winners = serializers.IntegerField(read_only=True, min_value=0)
    contacted_winners = serializers.IntegerField(read_only=True, min_value=0)
    confirmed_winners = serializers.IntegerField(read_only=True, min_value=0)
    delivered_prizes = serializers.IntegerField(read_only=True, min_value=0)
    disqualified_winners = serializers.IntegerField(read_only=True, min_value=0)
    unassigned_prizes = serializers.IntegerField(read_only=True, min_value=0)
    overallocated_prizes = serializers.IntegerField(read_only=True, min_value=0)
    pending_delivery = serializers.IntegerField(read_only=True, min_value=0)
    total_estimated_value = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    delivery_rate = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    currency = serializers.CharField(read_only=True)


class ContestSponsorStatisticsSerializer(serializers.Serializer):
    sponsor_id = serializers.IntegerField(read_only=True, min_value=0)
    total_clicks = serializers.IntegerField(read_only=True, min_value=0)
    unique_visitors = serializers.IntegerField(read_only=True, min_value=0)
    prize_types = serializers.IntegerField(read_only=True, min_value=0)
    total_prizes = serializers.IntegerField(read_only=True, min_value=0)
    unvalued_prizes = serializers.IntegerField(read_only=True, min_value=0)
    delivered_prizes = serializers.IntegerField(read_only=True, min_value=0)
    total_estimated_value = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    sponsor_name = serializers.CharField(read_only=True)
    sponsor_type = serializers.CharField(read_only=True)
    role = serializers.ChoiceField(choices=ContestSponsor._meta.get_field("role").choices, read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    currency = serializers.CharField(read_only=True)


class ContestConversionStatisticsSerializer(serializers.Serializer):
    starts_to_views_ratio = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    participants_to_views_ratio = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    participants_to_starts_ratio = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    sponsor_clicks_to_views_ratio = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)
    shares_to_views_ratio = serializers.DecimalField(max_digits=30, decimal_places=2, read_only=True, coerce_to_string=True)


class ContestStatisticsSerializer(serializers.Serializer):
    contest = ContestStatisticsInfoSerializer(read_only=True)
    marketing = ContestMarketingStatisticsSerializer(read_only=True)
    participation = ContestParticipationStatisticsSerializer(read_only=True)
    prizes = ContestPrizeStatisticsSerializer(read_only=True)
    conversion = ContestConversionStatisticsSerializer(read_only=True)
    sponsors = ContestSponsorStatisticsSerializer(many=True, read_only=True)
