from datetime import timedelta

from django.db import transaction
from django.core.exceptions import ValidationError
from django.db.models import (
    Prefetch,
    Exists,
    OuterRef,
    F,
    Q,
)
from django.utils import timezone
from django.utils.cache import (
    patch_cache_control,
    patch_vary_headers,
)

from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated, BasePermission
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.response import Response

from drf_spectacular.utils import (
    extend_schema,
    OpenApiParameter,
    OpenApiTypes,
    OpenApiResponse,
    OpenApiExample,
)

from .models import (
    Contest,
    ContestSponsor,
    Prize,
    Question,
    Choice,
    Participation,
    ContestDraw,
    ContestEvent,
    Winner,
)

from .serializers import (
    ContestListSerializer,
    ContestDetailSerializer,
    ContestSubmitSerializer,
    ParticipationResultSerializer,
    MyParticipationSerializer,
    MyParticipationStatusSerializer,
    ContestWinnersSerializer,
    ContestErrorSerializer,
    ContestEventCreateSerializer,
    ContestEventResultSerializer,
    ContestStatisticsSerializer,
)

from .services.events import register_contest_event
from .services.statistics import get_contest_statistics

from .services.participation import (
    submit_quiz_participation,
)

from .pagination import (
    MyParticipationPagination,
    OfficialWinnersPagination,
)


# =========================================================
# SWAGGER PARAMETERS
# =========================================================

LANGUAGE_PARAMETER = OpenApiParameter(
    name="lang",
    type=OpenApiTypes.STR,
    location=OpenApiParameter.QUERY,
    required=False,
    enum=["en", "rw"],
    default="en",
    description=(
        "Content language: English (en) "
        "or Kinyarwanda (rw)."
    ),
)


CONTEST_SLUG_PARAMETER = OpenApiParameter(
    name="slug",
    type=OpenApiTypes.STR,
    location=OpenApiParameter.PATH,
    required=True,
    description="Unique contest slug.",
)


# =========================================================
# PUBLIC CONTEST STATUSES
# =========================================================

PUBLIC_CONTEST_STATUSES = (
    Contest.Status.PUBLISHED,
    Contest.Status.CLOSED,
    Contest.Status.COMPLETED,
)


# =========================================================
# PUBLIC CONTEST QUERYSET
# =========================================================

def get_public_contests_queryset(
    include_questions=False,
):

    sponsors = ContestSponsor.objects.select_related(
        "sponsor",
        "sponsor__gym",
        "sponsor__coach",
        "sponsor__coach__user",
    )

    prizes = (
        Prize.objects
        .select_related(
            "sponsor",
            "sponsor__gym",
            "sponsor__coach",
            "sponsor__coach__user",
        )
        .prefetch_related(
            "translations",
        )
    )

    questions = Question.objects.all()

    if include_questions:

        choices = Choice.objects.prefetch_related(
            "translations",
        )

        questions = questions.prefetch_related(
            "translations",
            Prefetch(
                "choices",
                queryset=choices,
            ),
        )

    return (
        Contest.objects
        .filter(
            status__in=PUBLIC_CONTEST_STATUSES,
        )
        .prefetch_related(
            "translations",
            Prefetch(
                "contest_sponsors",
                queryset=sponsors,
            ),
            Prefetch(
                "prizes",
                queryset=prizes,
            ),
            Prefetch(
                "questions",
                queryset=questions,
            ),
        )
        .order_by(
            "-is_featured",
            "-starts_at",
            "-id",
        )
    )


# =========================================================
# PUBLIC WINNERS QUERYSET
# =========================================================

def get_public_winners_queryset(contest=None):

    now = timezone.now()

    queryset = (
        Winner.objects
        .filter(
            draw__contest__status=Contest.Status.COMPLETED,
            draw__contest__ends_at__lte=now,
            participation__contest_id=F("draw__contest_id"),
            participation__is_eligible=True,
            participation__accepted_rules=True,
            prize__contest_id=F("draw__contest_id"),
            is_published=True,
            published_at__isnull=False,
            published_at__gte=F("draw__contest__ends_at"),
            published_at__lte=now,
            status__in=(
                Winner.Status.CONFIRMED,
                Winner.Status.DELIVERED,
            ),
        )
        .filter(
            Q(status=Winner.Status.CONFIRMED)
            | Q(
                status=Winner.Status.DELIVERED,
                delivered_at__isnull=False,
                delivered_at__gte=F("draw__contest__ends_at"),
                delivered_at__lte=now,
            )
        )
        .select_related(
            "participation",
            "participation__user",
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
            "prize__display_order",
            "published_at",
            "id",
        )
    )

    if contest is not None:

        queryset = queryset.filter(
            draw__contest=contest,
        )

    return queryset


# =========================================================
# PERSONAL PARTICIPATION QUERYSET
# =========================================================

def get_user_participations_queryset(user):

    if not user or not user.is_authenticated:
        return Participation.objects.none()

    contest_draws = ContestDraw.objects.filter(
        contest_id=OuterRef("contest_id"),
    )

    active_winners = (
        Winner.objects
        .filter(
            draw__contest_id=F("participation__contest_id"),
            prize__contest_id=F("participation__contest_id"),
        )
        .exclude(status=Winner.Status.DISQUALIFIED)
        .select_related(
            "draw",
            "prize",
            "prize__sponsor",
            "prize__sponsor__gym",
            "prize__sponsor__coach",
            "prize__sponsor__coach__user",
        )
        .prefetch_related("prize__translations")
        .order_by("-created_at", "-id")
    )

    return (
        Participation.objects
        .filter(user=user)
        .exclude(contest__status=Contest.Status.DRAFT)
        .select_related("contest")
        .annotate(draw_exists=Exists(contest_draws))
        .prefetch_related(
            "contest__translations",
            Prefetch(
                "winner_records",
                queryset=active_winners,
                to_attr="active_winner_records",
            ),
        )
        .order_by("-submitted_at", "-id")
    )


# =========================================================
# LANGUAGE CONTEXT
# =========================================================

class ContestLanguageMixin:

    def get_serializer_context(self):

        context = super().get_serializer_context()

        language = self.request.query_params.get(
            "lang",
            "en",
        )

        if language not in ("en", "rw"):

            language = "en"

        context["language"] = language

        return context


# =========================================================
# PRIVATE RESPONSE CACHE PROTECTION
# =========================================================

class PrivateParticipationResponseMixin:

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):

        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs,
        )

        patch_cache_control(
            response,
            private=True,
            no_store=True,
            no_cache=True,
            max_age=0,
            must_revalidate=True,
        )

        patch_vary_headers(
            response,
            ("Authorization",),
        )

        return response


# =========================================================
# PUBLIC CONTEST CACHE PROTECTION
# =========================================================

class PublicContestResponseMixin:

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):

        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs,
        )

        # Avoid stale contest questions, statuses and winner information.

        patch_cache_control(
            response,
            no_store=True,
            no_cache=True,
            max_age=0,
            must_revalidate=True,
        )

        return response


# =========================================================
# PARTICIPATION ERROR HANDLING
# =========================================================

def get_participation_error_code(
    exc: ValidationError,
) -> str:

    code = getattr(exc, "code", None)

    if code:

        return code

    error_list = getattr(
        exc,
        "error_list",
        [],
    )

    for error in error_list:

        code = getattr(
            error,
            "code",
            None,
        )

        if code:

            return code

    return "invalid_submission"


def get_participation_error_status(
    code: str,
) -> int:

    error_statuses = {
        "authentication_required":
            status.HTTP_401_UNAUTHORIZED,

        "inactive_account":
            status.HTTP_403_FORBIDDEN,

        "contest_not_found":
            status.HTTP_404_NOT_FOUND,

        "already_participated":
            status.HTTP_409_CONFLICT,

        "contest_unavailable":
            status.HTTP_409_CONFLICT,

        "contest_not_started":
            status.HTTP_409_CONFLICT,

        "contest_ended":
            status.HTTP_409_CONFLICT,

        "unsupported_contest_type":
            status.HTTP_400_BAD_REQUEST,

        "rules_not_accepted":
            status.HTTP_400_BAD_REQUEST,

        "invalid_submission":
            status.HTTP_400_BAD_REQUEST,
    }

    return error_statuses.get(
        code,
        status.HTTP_400_BAD_REQUEST,
    )


# =========================================================
# CONTEST NOT FOUND RESPONSE
# =========================================================

def contest_not_found_response():

    return Response(
        {
            "code": "contest_not_found",
            "detail": [
                "Contest not found.",
            ],
        },
        status=status.HTTP_404_NOT_FOUND,
    )


# =========================================================
# PUBLIC CONTEST LIST
# =========================================================

class ContestListView(
    PublicContestResponseMixin,
    ContestLanguageMixin,
    generics.ListAPIView,
):

    serializer_class = ContestListSerializer

    permission_classes = [AllowAny]

    def get_queryset(self):

        return get_public_contests_queryset()

    @extend_schema(
        tags=["Contests"],
        summary="List public contests",
        description=(
            "Returns published, closed and completed "
            "RwandaFitness contests with sponsors, prizes "
            "and localized content. Draft and canceled "
            "contests are excluded."
        ),
        parameters=[LANGUAGE_PARAMETER],
    )
    def get(self, request, *args, **kwargs):

        return super().get(
            request,
            *args,
            **kwargs,
        )


# =========================================================
# CURRENT CONTESTS
# =========================================================

class CurrentContestListView(
    PublicContestResponseMixin,
    ContestLanguageMixin,
    generics.ListAPIView,
):

    serializer_class = ContestListSerializer

    permission_classes = [AllowAny]

    def get_queryset(self):

        now = timezone.now()

        return get_public_contests_queryset().filter(
            status=Contest.Status.PUBLISHED,
            starts_at__lte=now,
            ends_at__gt=now,
        )

    @extend_schema(
        tags=["Contests"],
        summary="List currently open contests",
        description=(
            "Returns published contests currently "
            "accepting participants."
        ),
        parameters=[LANGUAGE_PARAMETER],
    )
    def get(self, request, *args, **kwargs):

        return super().get(
            request,
            *args,
            **kwargs,
        )


# =========================================================
# PUBLIC CONTEST DETAIL
# =========================================================

class ContestDetailView(
    PublicContestResponseMixin,
    ContestLanguageMixin,
    generics.RetrieveAPIView,
):

    serializer_class = ContestDetailSerializer

    permission_classes = [AllowAny]

    lookup_field = "slug"

    def get_queryset(self):

        return get_public_contests_queryset(
            include_questions=True,
        )

    @extend_schema(
        tags=["Contests"],
        summary="Retrieve contest details",
        description=(
            "Returns contest information, rules, sponsors, "
            "prizes, and questions with available choices only "
            "during the official participation period. "
            "Correct answers and explanations are not "
            "included in the public response."
        ),
        parameters=[LANGUAGE_PARAMETER],
        responses={
            200: ContestDetailSerializer,

            404: OpenApiResponse(
                description="Contest not found.",
            ),
        },
    )
    def get(self, request, *args, **kwargs):

        return super().get(
            request,
            *args,
            **kwargs,
        )


# =========================================================
# CONTEST PARTICIPATION SUBMISSION
# =========================================================

class ContestSubmitView(
    PrivateParticipationResponseMixin,
    ContestLanguageMixin,
    generics.GenericAPIView,
):

    serializer_class = ContestSubmitSerializer

    permission_classes = [IsAuthenticated]

    lookup_field = "slug"

    queryset = Contest.objects.filter(
        status__in=PUBLIC_CONTEST_STATUSES,
    )

    @extend_schema(
        tags=["Contests"],
        summary="Submit contest participation",
        description=(
            "Allows an authenticated user to participate "
            "in a quiz contest. All questions must be "
            "answered exactly once and the contest rules "
            "must be accepted. Only one participation "
            "per user and contest is allowed. "
            "The score and eligibility are calculated "
            "on the server and are not disclosed "
            "in the submission response."
        ),
        parameters=[
            LANGUAGE_PARAMETER,
            CONTEST_SLUG_PARAMETER,
        ],
        request=ContestSubmitSerializer,
        responses={
            201: ParticipationResultSerializer,

            400: OpenApiResponse(
                response=OpenApiTypes.OBJECT,
                description=(
                    "Invalid request data or invalid "
                    "contest answers. Serializer errors "
                    "are returned by field. Business errors "
                    "contain a code and a list of messages."
                ),
            ),

            401: OpenApiResponse(
                description="Authentication required.",
            ),

            403: OpenApiResponse(
                description="Permission denied.",
            ),

            404: OpenApiResponse(
                response=ContestErrorSerializer,
                description="Contest not found.",
            ),

            409: OpenApiResponse(
                response=ContestErrorSerializer,
                description=(
                    "The user has already participated "
                    "or the contest is not accepting "
                    "participations."
                ),
            ),
        },
        examples=[
            OpenApiExample(
                name="Quiz participation",
                description=(
                    "Illustrative example with fictional IDs. "
                    "Replace these IDs with the actual "
                    "question and choice IDs returned "
                    "by the contest detail endpoint. "
                    "Answer every question in the contest."
                ),
                value={
                    "accepted_rules": True,
                    "answers": [
                        {
                            "question_id": 101,
                            "choice_id": 501,
                        },
                        {
                            "question_id": 102,
                            "choice_id": 506,
                        },
                    ],
                },
                request_only=True,
            ),
            OpenApiExample(
                name="Successful participation",
                value={
                    "id": 3,
                    "contest_slug": "fitness-knowledge-quiz",
                    "accepted_rules": True,
                    "submitted_at": (
                        "2026-12-12T16:30:00+02:00"
                    ),
                    "message": (
                        "Your participation has been "
                        "successfully submitted."
                    ),
                },
                response_only=True,
                status_codes=["201"],
            ),
            OpenApiExample(
                name="Already participated",
                value={
                    "code": "already_participated",
                    "detail": [
                        "You have already participated "
                        "in this contest."
                    ],
                },
                response_only=True,
                status_codes=["409"],
            ),
        ],
    )
    def post(self, request, *args, **kwargs):

        slug = self.kwargs["slug"]

        # -------------------------------------------------
        # RETRIEVE CONTEST
        # -------------------------------------------------

        contest = (
            self.get_queryset()
            .filter(slug=slug)
            .only("id")
            .first()
        )

        if contest is None:

            return contest_not_found_response()

        self.check_object_permissions(
            request,
            contest,
        )

        # -------------------------------------------------
        # VALIDATE REQUEST DATA
        # -------------------------------------------------

        serializer = self.get_serializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        # -------------------------------------------------
        # SUBMIT PARTICIPATION
        # -------------------------------------------------

        try:

            participation = submit_quiz_participation(
                contest_id=contest.pk,
                user=request.user,
                answers=serializer.get_answers_mapping(),
                accepted_rules=(
                    serializer.validated_data[
                        "accepted_rules"
                    ]
                ),
            )

        except ValidationError as exc:

            error_code = get_participation_error_code(
                exc,
            )

            error_status = get_participation_error_status(
                error_code,
            )

            return Response(
                {
                    "code": error_code,
                    "detail": exc.messages,
                },
                status=error_status,
            )

        # -------------------------------------------------
        # SERIALIZE PARTICIPATION RESULT
        # -------------------------------------------------

        result_serializer = ParticipationResultSerializer(
            participation,
            context=self.get_serializer_context(),
        )

        return Response(
            result_serializer.data,
            status=status.HTTP_201_CREATED,
        )


# =========================================================
# MY PARTICIPATIONS
# =========================================================

class MyParticipationListView(
    PrivateParticipationResponseMixin,
    ContestLanguageMixin,
    generics.ListAPIView,
):

    serializer_class = MyParticipationSerializer

    permission_classes = [IsAuthenticated]

    pagination_class = MyParticipationPagination

    queryset = Participation.objects.none()

    def get_queryset(self):

        return get_user_participations_queryset(
            self.request.user,
        )

    @extend_schema(
        tags=["Contests"],
        summary="List my contest participations",
        description=(
            "Returns the contest participation history "
            "of the authenticated user. Participations "
            "belonging to other users are never included. "
            "Canceled contests remain visible in the "
            "personal history. Scores and eligibility "
            "are only disclosed when the contest has "
            "ended and its status is closed or completed. "
            "Includes draw completion and personal winner details "
            "subject to publication rules."
        ),
        parameters=[LANGUAGE_PARAMETER],
        responses={
            200: MyParticipationSerializer(many=True),

            401: OpenApiResponse(
                description="Authentication required.",
            ),

            403: OpenApiResponse(
                description="Permission denied.",
            ),
        },
    )
    def get(self, request, *args, **kwargs):

        return super().get(
            request,
            *args,
            **kwargs,
        )


# =========================================================
# MY PARTICIPATION STATUS
# =========================================================

class MyParticipationStatusView(
    PrivateParticipationResponseMixin,
    ContestLanguageMixin,
    generics.GenericAPIView,
):

    serializer_class = MyParticipationStatusSerializer

    permission_classes = [IsAuthenticated]

    queryset = Participation.objects.none()

    def get_queryset(self):

        return get_user_participations_queryset(
            self.request.user,
        )

    @extend_schema(
        tags=["Contests"],
        summary="Retrieve my participation status",
        description=(
            "Checks whether the authenticated user has "
            "already participated in the specified contest. "
            "Returns the user's participation when it exists, "
            "or has_participated=false when the public "
            "contest exists but the user has not participated. "
            "Scores and eligibility remain confidential "
            "until the contest has ended and is officially "
            "closed or completed. A canceled contest is "
            "accessible only to users who participated in it. "
            "Includes draw completion and personal winner details "
            "subject to publication rules."
        ),
        parameters=[
            LANGUAGE_PARAMETER,
            CONTEST_SLUG_PARAMETER,
        ],
        responses={
            200: MyParticipationStatusSerializer,

            401: OpenApiResponse(
                description="Authentication required.",
            ),

            403: OpenApiResponse(
                description="Permission denied.",
            ),

            404: OpenApiResponse(
                response=ContestErrorSerializer,
                description="Contest not found.",
            ),
        },
        examples=[
            OpenApiExample(
                name="User has not participated",
                value={
                    "has_participated": False,
                    "participation": None,
                },
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                name="Participation during an open contest",
                value={
                    "has_participated": True,
                    "participation": {
                        "id": 5,
                        "contest_id": 1,
                        "contest_slug": (
                            "fitness-knowledge-quiz"
                        ),
                        "contest_title": (
                            "How Well Do You Know Fitness?"
                        ),
                        "contest_cover_image": None,
                        "contest_status": "published",
                        "contest_type": "quiz",
                        "starts_at": (
                            "2026-12-12T00:00:00+02:00"
                        ),
                        "ends_at": (
                            "2026-12-20T23:59:00+02:00"
                        ),
                        "draw_at": (
                            "2026-12-21T12:00:00+02:00"
                        ),
                        "accepted_rules": True,
                        "submitted_at": (
                            "2026-12-12T17:21:48+02:00"
                        ),
                        "results_available": False,
                        "score": None,
                        "maximum_score": 5,
                        "score_percentage": None,
                        "is_eligible": None,
                        "draw_completed": False,
                        "has_won": None,
                        "winner": None,
                    },
                },
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                name="Contest not found",
                value={
                    "code": "contest_not_found",
                    "detail": [
                        "Contest not found.",
                    ],
                },
                response_only=True,
                status_codes=["404"],
            ),
        ],
    )
    def get(self, request, *args, **kwargs):

        slug = self.kwargs["slug"]

        # -------------------------------------------------
        # RETRIEVE USER'S OWN PARTICIPATION
        # -------------------------------------------------

        participation = (
            self.get_queryset()
            .filter(
                contest__slug=slug,
            )
            .exclude(
                contest__status=Contest.Status.DRAFT,
            )
            .first()
        )

        # -------------------------------------------------
        # USER HAS ALREADY PARTICIPATED
        # -------------------------------------------------

        if participation is not None:

            self.check_object_permissions(
                request,
                participation,
            )

            serializer = self.get_serializer(
                instance={
                    "has_participated": True,
                    "participation": participation,
                },
            )

            return Response(
                serializer.data,
                status=status.HTTP_200_OK,
            )

        # -------------------------------------------------
        # VERIFY PUBLIC CONTEST EXISTS
        # -------------------------------------------------

        contest_exists = Contest.objects.filter(
            slug=slug,
            status__in=PUBLIC_CONTEST_STATUSES,
        ).exists()

        if not contest_exists:

            return contest_not_found_response()

        # -------------------------------------------------
        # USER HAS NOT PARTICIPATED
        # -------------------------------------------------

        serializer = self.get_serializer(
            instance={
                "has_participated": False,
                "participation": None,
            },
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


# =========================================================
# PUBLIC CONTEST WINNERS
# =========================================================

class ContestWinnersView(
    PublicContestResponseMixin,
    ContestLanguageMixin,
    generics.GenericAPIView,
):

    serializer_class = ContestWinnersSerializer

    permission_classes = [AllowAny]

    lookup_field = "slug"

    queryset = Contest.objects.filter(
        status__in=PUBLIC_CONTEST_STATUSES,
    ).prefetch_related(
        "translations",
    )

    @extend_schema(
        tags=["Contests"],
        summary="Retrieve official contest winners",
        description=(
            "Returns officially published winners "
            "for the specified contest. Only confirmed "
            "or delivered winners from completed contests "
            "are publicly accessible. "
            "Winner names are partially masked. "
            "Email addresses, phone numbers, scores, "
            "administrative notes and draw audit data "
            "are never included. "
            "An empty winners list is returned when "
            "no winners have been officially published. "
            "Draft and canceled contests are excluded."
        ),
        parameters=[
            LANGUAGE_PARAMETER,
            CONTEST_SLUG_PARAMETER,
        ],
        responses={
            200: ContestWinnersSerializer,

            404: OpenApiResponse(
                response=ContestErrorSerializer,
                description="Contest not found.",
            ),
        },
        examples=[
            OpenApiExample(
                name="Official published winners",
                value={
                    "contest_slug": (
                        "fitness-knowledge-quiz"
                    ),
                    "contest_title": (
                        "How Well Do You Know Fitness?"
                    ),
                    "contest_status": "completed",
                    "winners": [
                        {
                            "id": 1,
                            "winner_name": "Eric M.",
                            "prize": {
                                "id": 1,
                                "name": (
                                    "1 Month Free Gym Membership"
                                ),
                                "image": None,
                                "sponsor": {
                                    "id": 1,
                                    "name": "Fitness Point",
                                },
                            },
                            "is_delivered": False,
                            "published_at": (
                                "2026-12-21T14:00:00+02:00"
                            ),
                        },
                    ],
                },
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                name="Winners not yet published",
                value={
                    "contest_slug": (
                        "fitness-knowledge-quiz"
                    ),
                    "contest_title": (
                        "How Well Do You Know Fitness?"
                    ),
                    "contest_status": "completed",
                    "winners": [],
                },
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                name="Contest awaiting draw",
                value={
                    "contest_slug": (
                        "fitness-knowledge-quiz"
                    ),
                    "contest_title": (
                        "How Well Do You Know Fitness?"
                    ),
                    "contest_status": "closed",
                    "winners": [],
                },
                response_only=True,
                status_codes=["200"],
            ),
            OpenApiExample(
                name="Contest not found",
                value={
                    "code": "contest_not_found",
                    "detail": [
                        "Contest not found.",
                    ],
                },
                response_only=True,
                status_codes=["404"],
            ),
        ],
    )
    def get(self, request, *args, **kwargs):

        slug = self.kwargs["slug"]

        # -------------------------------------------------
        # RETRIEVE PUBLIC CONTEST
        # -------------------------------------------------

        contest = (
            self.get_queryset()
            .filter(
                slug=slug,
            )
            .first()
        )

        if contest is None:

            return contest_not_found_response()

        self.check_object_permissions(
            request,
            contest,
        )

        # -------------------------------------------------
        # RETRIEVE OFFICIALLY PUBLISHED WINNERS
        # -------------------------------------------------

        contest.public_winners = list(
            get_public_winners_queryset(
                contest,
            )
        )

        # -------------------------------------------------
        # SERIALIZE PUBLIC RESULTS
        # -------------------------------------------------

        serializer = self.get_serializer(
            instance=contest,
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )
        
# =========================================================
# OFFICIAL WINNERS LIST
# =========================================================

class OfficialWinnersListView(
    PublicContestResponseMixin,
    ContestLanguageMixin,
    generics.ListAPIView,
):

    serializer_class = ContestWinnersSerializer

    permission_classes = [AllowAny]

    pagination_class = OfficialWinnersPagination

    queryset = Contest.objects.none()

    def get_queryset(self):

        public_winners = get_public_winners_queryset()

        return (
            Contest.objects
            .filter(
                status=Contest.Status.COMPLETED,
                id__in=public_winners.values(
                    "draw__contest_id",
                ).order_by(),
            )
            .prefetch_related(
                "translations",
            )
            .order_by(
                "-ends_at",
                "-id",
            )
        )

    @extend_schema(
        tags=["Contests"],
        summary="List official contest winners",
        description=(
            "Returns completed contests with officially "
            "published winners. Results are paginated "
            "and ordered by contest closing date. "
            "Winner names are partially masked. "
            "Private participant information is never "
            "included. Contests without publicly "
            "published winners are excluded."
        ),
        parameters=[
            LANGUAGE_PARAMETER,
        ],
        responses={
            200: ContestWinnersSerializer(many=True),
        },
    )
    def get(self, request, *args, **kwargs):

        return super().get(
            request,
            *args,
            **kwargs,
        )

    def list(self, request, *args, **kwargs):

        queryset = self.filter_queryset(
            self.get_queryset(),
        )

        page = self.paginate_queryset(queryset)

        contests = list(
            page if page is not None else queryset
        )

        contest_ids = [
            contest.pk
            for contest in contests
        ]

        winners_by_contest = {
            contest_id: []
            for contest_id in contest_ids
        }

        if contest_ids:

            winners = (
                get_public_winners_queryset()
                .filter(
                    draw__contest_id__in=contest_ids,
                )
                .select_related("draw")
            )

            for winner in winners:

                winners_by_contest[
                    winner.draw.contest_id
                ].append(winner)

        for contest in contests:

            contest.public_winners = (
                winners_by_contest[contest.pk]
            )

        serializer = self.get_serializer(
            contests,
            many=True,
        )

        if page is not None:

            return self.get_paginated_response(
                serializer.data,
            )

        return Response(serializer.data)        

# =========================================================
# MARKETING EVENTS AND PRIVATE STATISTICS
# =========================================================


class ContestEventThrottle(SimpleRateThrottle):
    scope = "contest_events"
    rate = "60/min"

    def get_cache_key(self, request, view):
        if request.user.is_authenticated:
            ident = f"user:{request.user.pk}"
        else:
            ident = f"ip:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class CanViewContestStatistics(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user.is_authenticated and user.is_active and user.is_staff
            and user.has_perms((
                "contests.view_contest",
                "contests.view_contestevent",
                "contests.view_participation",
                "contests.view_winner",
            ))
        )


class ContestEventCreateView(
    PrivateParticipationResponseMixin, generics.GenericAPIView
):
    serializer_class = ContestEventCreateSerializer
    permission_classes = [AllowAny]
    throttle_classes = [ContestEventThrottle]
    queryset = Contest.objects.filter(status__in=PUBLIC_CONTEST_STATUSES)
    lookup_field = "slug"

    @extend_schema(
        tags=["Contests"], summary="Register a marketing event",
        parameters=[CONTEST_SLUG_PARAMETER],
        request=ContestEventCreateSerializer,
        responses={
            200: ContestEventResultSerializer,
            201: ContestEventResultSerializer,
            400: OpenApiResponse(description="Invalid event data."),
            401: OpenApiResponse(description="Invalid authentication."),
            403: ContestErrorSerializer,
            404: ContestErrorSerializer,
            409: ContestErrorSerializer,
            429: OpenApiResponse(description="Rate limit exceeded."),
        },
    )
    @transaction.atomic
    def post(self, request, *args, **kwargs):
        contest = self.get_queryset().select_for_update().filter(
            slug=self.kwargs["slug"]
        ).first()
        if contest is None:
            return contest_not_found_response()
        self.check_object_permissions(request, contest)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        visitor_id = str(data["visitor_id"]) if data.get("visitor_id") else ""
        user = request.user if request.user.is_authenticated else None
        if user is not None and not user.is_active:
            return Response({"code": "inactive_account", "detail": ["Inactive account."]}, status=403)

        # Deduplicate views for the same tracked identity within 30 seconds.
        if data["event_type"] == ContestEvent.EventType.VIEW:
            recent = ContestEvent.objects.filter(
                contest=contest, event_type=ContestEvent.EventType.VIEW,
                created_at__gte=timezone.now() - timedelta(seconds=30),
            )
            if user is not None:
                recent = recent.filter(user=user)
            else:
                recent = recent.filter(user__isnull=True, session_key=visitor_id)
            existing = recent.order_by("-created_at", "-id").first()
            if existing is not None:
                return Response(ContestEventResultSerializer(existing).data, status=200)

        try:
            event = register_contest_event(
                contest_id=contest.pk, event_type=data["event_type"],
                user=user, sponsor_id=data.get("sponsor_id"),
                session_key=visitor_id,
            )
        except ValidationError as exc:
            code = get_participation_error_code(exc)
            http_status = 409 if code == "contest_not_open" else get_participation_error_status(code)
            return Response({"code": code, "detail": exc.messages}, status=http_status)
        return Response(ContestEventResultSerializer(event).data, status=201)


class ContestStatisticsView(
    PrivateParticipationResponseMixin, generics.GenericAPIView
):
    serializer_class = ContestStatisticsSerializer
    permission_classes = [IsAuthenticated, CanViewContestStatistics]
    queryset = Contest.objects.all()
    lookup_field = "slug"

    @extend_schema(
        tags=["Contest Administration"], summary="Retrieve private contest statistics",
        parameters=[CONTEST_SLUG_PARAMETER],
        responses={200: ContestStatisticsSerializer,
                   401: OpenApiResponse(description="Authentication required."),
                   403: OpenApiResponse(description="Permission denied."),
                   404: ContestErrorSerializer},
    )
    def get(self, request, *args, **kwargs):
        contest = self.get_queryset().filter(slug=self.kwargs["slug"]).first()
        if contest is None:
            return contest_not_found_response()
        self.check_object_permissions(request, contest)
        try:
            report = get_contest_statistics(contest_id=contest.pk)
        except ValidationError as exc:
            code = get_participation_error_code(exc)
            return Response({"code": code, "detail": exc.messages},
                            status=get_participation_error_status(code))
        return Response(self.get_serializer(instance=report).data)
