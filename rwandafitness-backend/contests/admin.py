from django import forms
from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.contrib.admin.utils import unquote
from django.template.response import TemplateResponse
from django.core.exceptions import ValidationError
from django.db import transaction
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.http import require_safe
from .services.statistics import get_contest_statistics

from .services.publication import (
    validate_contest_for_publication,
    publish_contest,
)

from .services.duplication import duplicate_contest
from .services.closure import close_contest
from .services.cancellation import (
    cancel_contest,
    validate_contest_for_cancellation,
)
from .services.results import finalize_contest_results
from .services.draw import perform_contest_draw
from .services.replacement import perform_replacement_draw
from .services.winners import (
    mark_winner_contacted,
    confirm_winner,
    mark_winner_delivered,
    publish_winner,
    unpublish_winner,
    disqualify_winner,
)

from .forms import (
    QuestionAdminForm,
    ChoiceAdminForm,
    ChoiceInlineFormSet,
)

from .models import (
    Sponsor,
    Contest,
    ContestTranslation,
    ContestSponsor,
    Prize,
    PrizeTranslation,
    Question,
    Choice,
    Participation,
    ParticipationAnswer,
    ContestDraw,
    Winner,
    ContestEvent,
    ContestNotificationJob,
)


# =========================================================
# INLINE MODELS
# =========================================================

class ContestTranslationInline(admin.StackedInline):
    model = ContestTranslation
    extra = 0
    max_num = 2


class ContestSponsorInline(admin.TabularInline):
    model = ContestSponsor
    extra = 0

    autocomplete_fields = (
        "sponsor",
    )

    ordering = (
        "display_order",
    )


class PrizeInline(admin.TabularInline):
    model = Prize
    extra = 0
    show_change_link = True

    autocomplete_fields = (
        "sponsor",
    )

    fields = (
        "name",
        "sponsor",
        "quantity",
        "estimated_value",
        "display_order",
    )


class PrizeTranslationInline(admin.StackedInline):
    model = PrizeTranslation
    extra = 0
    max_num = 2


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0
    show_change_link = True

    fields = (
        "text",
        "points",
        "display_order",
    )

    ordering = (
        "display_order",
        "id",
    )


# =========================================================
# BILINGUAL CHOICE INLINE
# =========================================================

class ChoiceInlineAdminForm(ChoiceAdminForm):

    def _get_validation_exclusions(self):
        exclusions = super()._get_validation_exclusions()

        # The correct answer is validated globally
        # by the inline formset.
        exclusions.add("is_correct")

        return exclusions


class ChoiceInline(admin.TabularInline):
    model = Choice

    form = ChoiceInlineAdminForm
    formset = ChoiceInlineFormSet

    extra = 0
    show_change_link = False

    fields = (
        "text",
        "text_rw",
        "is_correct",
        "display_order",
    )

    ordering = (
        "display_order",
        "id",
    )


# =========================================================
# READ-ONLY INLINES
# =========================================================

class ParticipationAnswerInline(admin.TabularInline):
    model = ParticipationAnswer

    extra = 0
    can_delete = False

    fields = (
        "question",
        "selected_choice",
        "is_correct",
        "points_awarded",
    )

    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class WinnerInline(admin.TabularInline):
    model = Winner

    extra = 0
    can_delete = False
    show_change_link = True

    fields = (
        "participation",
        "prize",
        "status",
        "is_published",
    )

    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# =========================================================
# SPONSOR ADMIN
# =========================================================

@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "sponsor_type",
        "linked_profile",
        "display_city",
        "is_active",
        "created_at",
    )

    list_filter = (
        "sponsor_type",
        "is_active",
        "created_at",
    )

    search_fields = (
        "name",
        "slug",
        "email",
        "phone",
        "contact_person",
        "gym__name",
        "coach__user__full_name",
    )

    prepopulated_fields = {
        "slug": ("name",),
    }

    raw_id_fields = (
        "gym",
        "coach",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    list_select_related = (
        "gym",
        "coach__user",
    )

    fieldsets = (
        (
            "Sponsor information",
            {
                "fields": (
                    "name",
                    "slug",
                    "sponsor_type",
                    "is_active",
                ),
            },
        ),
        (
            "RwandaFitness profile",
            {
                "fields": (
                    "gym",
                    "coach",
                ),
                "description": (
                    "Link an existing gym or coach. "
                    "Leave both empty for an external sponsor."
                ),
            },
        ),
        (
            "Brand information",
            {
                "fields": (
                    "logo",
                    "description",
                    "website",
                ),
            },
        ),
        (
            "Contact information",
            {
                "fields": (
                    "contact_person",
                    "email",
                    "phone",
                ),
            },
        ),
        (
            "System information",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    identity_fields = ("name", "slug", "sponsor_type", "gym", "coach")

    def related_contests(self, obj):
        from django.db.models import Q
        return Contest.objects.filter(
            Q(contest_sponsors__sponsor_id=obj.pk)
            | Q(prizes__sponsor_id=obj.pk)
            | Q(events__sponsor_id=obj.pk)
        ).distinct()

    def has_history(self, obj):
        return self.related_contests(obj).exclude(
            status=Contest.Status.DRAFT,
        ).exists()

    def has_unfinished_contests(self, obj):
        return any(
            contest.status not in (Contest.Status.DRAFT, Contest.Status.CANCELED)
            and not contest.results_are_finalized
            for contest in self.related_contests(obj)
        )

    def has_references(self, obj):
        return self.related_contests(obj).exists()

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj is not None:
            if self.has_history(obj):
                fields.extend(self.identity_fields)
            if obj.is_active and self.has_unfinished_contests(obj):
                fields.append("is_active")
        return fields

    def get_prepopulated_fields(self, request, obj=None):
        if obj is not None and self.has_history(obj):
            return {}
        return super().get_prepopulated_fields(request, obj)

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    def has_delete_permission(self, request, obj=None):
        if obj is not None and self.has_references(obj):
            return False
        return super().has_delete_permission(request, obj)

    def lock_sponsor(self, pk):
        locked = Sponsor.objects.select_for_update().filter(pk=pk).first()
        if locked is None:
            raise PermissionDenied("The sponsor no longer exists.")
        return locked

    @transaction.atomic
    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        if request.method == "POST" and object_id is not None:
            obj = self.get_object(request, unquote(object_id))
            if obj is not None:
                self.lock_sponsor(obj.pk)
        return super().changeform_view(request, object_id, form_url, extra_context)

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        if not change:
            return super().save_model(request, obj, form, change)

        locked = self.lock_sponsor(obj.pk)
        fields = set(form.changed_data).intersection({
            "name", "slug", "sponsor_type", "gym", "coach", "is_active",
            "logo", "description", "website", "contact_person", "email", "phone",
        })
        if self.has_history(locked) and fields.intersection(self.identity_fields):
            raise PermissionDenied("A historical sponsor's identity cannot be changed.")
        if ("is_active" in fields and not obj.is_active
                and self.has_unfinished_contests(locked)):
            raise PermissionDenied("A sponsor of an unfinished contest cannot be deactivated.")
        if fields:
            obj.save(update_fields=sorted(fields | {"updated_at"}))
        obj.refresh_from_db()

    @transaction.atomic
    def delete_model(self, request, obj):
        locked = self.lock_sponsor(obj.pk)
        if self.has_references(locked):
            raise PermissionDenied("A referenced sponsor cannot be deleted.")
        return super().delete_model(request, locked)

    @admin.display(description="Linked profile")
    def linked_profile(self, obj):

        if obj.gym_id:
            return f"Gym: {obj.gym.name}"

        if obj.coach_id:
            return f"Coach: {obj.coach.user.full_name}"

        return "External sponsor"


# =========================================================
# CONTEST ADMIN
# =========================================================

def lock_draft_contest(contest_id):
    contest = Contest.objects.select_for_update().filter(pk=contest_id).first()
    if contest is None or contest.status != Contest.Status.DRAFT:
        raise PermissionDenied("Only draft contests can be modified.")
    return contest


class DraftContestChildAdminMixin:
    """Serialize child writes against publication using the contest row."""

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "contest":
            kwargs["queryset"] = Contest.objects.filter(status=Contest.Status.DRAFT)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def get_readonly_fields(self, request, obj=None):
        fields = tuple(super().get_readonly_fields(request, obj))
        # Keep the parent immutable once the child has been created.
        return fields + ("contest",) if obj else fields

    def lock_existing_parent(self, obj):
        contest_id = self.model.objects.filter(pk=obj.pk).values_list(
            "contest_id", flat=True,
        ).first()
        if contest_id is None:
            raise PermissionDenied("The object no longer exists.")
        lock_draft_contest(contest_id)
        if not self.model.objects.filter(pk=obj.pk, contest_id=contest_id).exists():
            raise PermissionDenied("The object has changed. Reload the form.")
        return contest_id

    @transaction.atomic
    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        if request.method == "POST" and object_id is not None:
            obj = self.get_object(request, unquote(object_id))
            if obj is not None:
                self.lock_existing_parent(obj)
        return super().changeform_view(request, object_id, form_url, extra_context)

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        if change:
            if self.lock_existing_parent(obj) != obj.contest_id:
                raise PermissionDenied("Moving an existing object is not allowed.")
        else:
            lock_draft_contest(obj.contest_id)
        return super().save_model(request, obj, form, change)

    @transaction.atomic
    def save_formset(self, request, form, formset, change):
        self.lock_existing_parent(form.instance)
        return super().save_formset(request, form, formset, change)

    @transaction.atomic
    def delete_model(self, request, obj):
        self.lock_existing_parent(obj)
        return super().delete_model(request, obj)


@admin.register(Contest)
class ContestAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "contest_type",
        "status",
        "starts_at",
        "ends_at",
        "open_status",
        "is_featured",
        "results_finalized_at",
        "statistics_link",
    )

    list_filter = (
        "contest_type",
        "status",
        "is_featured",
        "starts_at",
    )

    search_fields = (
        "title",
        "slug",
        "translations__title",
    )

    prepopulated_fields = {
        "slug": ("title",),
    }

    readonly_fields = (
        "status",
        "created_by",
        "created_at",
        "updated_at",
        "open_status",
        "questions_count",
        "participants_count",
        "eligible_participants_count",
        "results_finalized_at",
        "results_finalized_by",
        "canceled_at",
        "canceled_by",
        "cancellation_reason",
    )

    date_hierarchy = "starts_at"

    ordering = (
        "-starts_at",
    )

    actions = (
        "validate_selected_contests",
        "publish_selected_contests",
        "close_selected_contests",
        "cancel_selected_contests",
        "perform_selected_contest_draws",
        "duplicate_selected_contests",
        "finalize_selected_contest_results",
    )

    inlines = [
        ContestTranslationInline,
        ContestSponsorInline,
        PrizeInline,
        QuestionInline,
    ]

    fieldsets = (
        (
            "Contest information",
            {
                "fields": (
                    "title",
                    "slug",
                    "contest_type",
                    "status",
                    "cover_image",
                    "is_featured",
                ),
            },
        ),
        (
            "Schedule",
            {
                "fields": (
                    "starts_at",
                    "ends_at",
                    "draw_at",
                    "open_status",
                ),
            },
        ),
        (
            "Participation rules",
            {
                "fields": (
                    "minimum_score_percentage",
                ),
            },
        ),
        (
            "Statistics",
            {
                "fields": (
                    "questions_count",
                    "participants_count",
                    "eligible_participants_count",
                ),
            },
        ),
        (
            "Official results",
            {"fields": ("results_finalized_at", "results_finalized_by")},
        ),
        (
            "Cancellation information",
            {
                "fields": ("canceled_at", "canceled_by", "cancellation_reason"),
                "classes": ("collapse",),
                "description": "Internal administrative information.",
            },
        ),
        (
            "System information",
            {
                "fields": (
                    "created_by",
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    def has_cancel_permission(self, request):
        user = request.user
        return (
            user.is_authenticated and user.is_active and user.is_staff
            and self.has_change_permission(request)
            and user.has_perms((
                "contests.change_contest",
                "contests.cancel_contest",
            ))
        )

    @admin.action(description="Cancel selected contest", permissions=["cancel"])
    def cancel_selected_contests(self, request, queryset):
        if not self.has_cancel_permission(request):
            raise PermissionDenied
        if request.POST.get("select_across") == "1" or queryset.count() != 1:
            self.message_user(request, "Select exactly one contest.", messages.ERROR)
            return
        contest = queryset.first()
        if contest is None:
            self.message_user(request, "Contest not found.", messages.ERROR)
            return
        if not self.has_change_permission(request, contest):
            raise PermissionDenied
        if contest.status == Contest.Status.CANCELED:
            self.message_user(request, "This contest is already canceled.", messages.INFO)
            return
        try:
            validate_contest_for_cancellation(contest)
        except ValidationError as exc:
            self.message_user(request, "; ".join(exc.messages), messages.ERROR)
            return

        class CancellationForm(forms.Form):
            confirm = forms.BooleanField(
                label="I confirm that this contest must be permanently canceled.",
            )
            reason = forms.CharField(
                label="Internal cancellation reason",
                max_length=2000,
                strip=True,
                widget=forms.Textarea(attrs={"rows": 5}),
            )

        form = CancellationForm(request.POST if "apply" in request.POST else None)
        if "apply" in request.POST and form.is_valid():
            try:
                with transaction.atomic():
                    locked = Contest.objects.select_for_update().get(pk=contest.pk)
                    if not self.has_change_permission(request, locked):
                        raise PermissionDenied
                    if locked.status == Contest.Status.CANCELED:
                        self.message_user(request, "This contest is already canceled.", messages.INFO)
                        return
                    canceled = cancel_contest(
                        contest_id=locked.pk,
                        operator=request.user,
                        reason=form.cleaned_data["reason"],
                    )
                    self.log_change(request, canceled, "Contest canceled.")
            except Contest.DoesNotExist:
                self.message_user(request, "Contest not found.", messages.ERROR)
            except ValidationError as exc:
                self.message_user(request, "; ".join(exc.messages), messages.ERROR)
            else:
                self.message_user(
                    request,
                    f"{canceled.title}: canceled. Notification job scheduled.",
                    messages.SUCCESS,
                )
            return

        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/contests/contest/confirm_cancellation.html", {
            **self.admin_site.each_context(request),
            "title": "Cancel selected contest",
            "opts": self.model._meta,
            "contest": contest,
            "form": form,
            "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
            "back_url": reverse(f"{self.admin_site.name}:contests_contest_changelist"),
        })

    def has_finalize_permission(self, request):
        user = request.user
        return (
            user.is_authenticated and user.is_active and user.is_staff
            and self.has_change_permission(request)
            and user.has_perms((
                "contests.change_contest", "contests.view_contestdraw",
                "contests.view_winner", "contests.view_participation",
                "contests.view_prize",
            ))
        )

    @admin.action(description="Finalize official contest results", permissions=["finalize"])
    def finalize_selected_contest_results(self, request, queryset):
        if not self.has_finalize_permission(request):
            raise PermissionDenied
        if request.POST.get("select_across") == "1" or queryset.count() != 1:
            self.message_user(request, "Select exactly one contest.", messages.ERROR)
            return
        contest = queryset.first()
        if not self.has_change_permission(request, contest):
            raise PermissionDenied
        if contest.status != Contest.Status.COMPLETED:
            self.message_user(request, "The draw must be completed first.", messages.ERROR)
            return
        if contest.results_finalized_at is not None:
            self.message_user(request, "Results are already finalized.", messages.INFO)
            return

        class FinalizationForm(forms.Form):
            confirm = forms.BooleanField(label="I confirm that the official results are ready for finalization.")
            allow_unassigned_prizes = forms.BooleanField(required=False, label="Allow unassigned prizes")
            reason = forms.CharField(required=False, max_length=2000, widget=forms.Textarea)

            def clean(self):
                data = super().clean()
                if data.get("allow_unassigned_prizes") and not data.get("reason"):
                    self.add_error("reason", "A reason is required when allowing unassigned prizes.")
                return data

        form = FinalizationForm(request.POST if "apply" in request.POST else None)
        if "apply" in request.POST and form.is_valid():
            try:
                finalize_contest_results(
                    contest_id=contest.pk, operator=request.user,
                    allow_unassigned_prizes=form.cleaned_data["allow_unassigned_prizes"],
                    reason=form.cleaned_data["reason"],
                )
            except ValidationError as exc:
                self.message_user(request, "; ".join(exc.messages), messages.ERROR)
            else:
                self.message_user(request, f"{contest.title}: official results finalized.", messages.SUCCESS)
            return
        return TemplateResponse(request, "admin/contests/contest/confirm_finalization.html", {
            **self.admin_site.each_context(request),
            "title": "Finalize official contest results",
            "opts": self.model._meta,
            "contest": contest,
            "form": form,
            "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
            "back_url": reverse(f"{self.admin_site.name}:contests_contest_changelist"),
        })

    def has_statistics_permission(self, request, obj=None):
        user = request.user
        return (
            user.is_authenticated and user.is_active and user.is_staff
            and self.has_view_permission(request, obj)
            and user.has_perms((
                "contests.view_contest", "contests.view_contestevent",
                "contests.view_participation", "contests.view_winner",
            ))
        )

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if request.user.has_perm("contests.view_participation"):
            return fieldsets
        return [
            (name, {**options, "fields": tuple(
                f for f in options["fields"]
                if f not in ("participants_count", "eligible_participants_count")
            )}) if name == "Statistics" else (name, options)
            for name, options in fieldsets
        ]

    def get_list_display(self, request):
        fields = super().get_list_display(request)
        if not self.has_statistics_permission(request):
            return tuple(f for f in fields if f != "statistics_link")
        return fields

    @admin.display(description="Statistics")
    def statistics_link(self, obj):
        url = reverse(
            f"{self.admin_site.name}:contests_contest_statistics",
            args=[obj.pk],
        )
        return format_html('<a href="{}">View report</a>', url)

    def get_urls(self):
        return [
            path(
                "<int:contest_id>/statistics/",
                self.admin_site.admin_view(require_safe(self.statistics_view)),
                name="contests_contest_statistics",
            ),
        ] + super().get_urls()

    def statistics_view(self, request, contest_id):
        if not self.has_statistics_permission(request):
            raise PermissionDenied
        contest = self.get_queryset(request).filter(pk=contest_id).first()
        if contest is None:
            raise Http404("Contest not found.")
        if not self.has_statistics_permission(request, contest):
            raise PermissionDenied
        try:
            report = get_contest_statistics(contest_id=contest.pk)
        except ValidationError as exc:
            if getattr(exc, "code", None) == "contest_not_found":
                raise Http404("Contest not found.") from exc
            raise
        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/contests/contest/statistics.html", {
            **self.admin_site.each_context(request),
            "title": f"Contest statistics — {contest.title}",
            "opts": self.model._meta,
            "report": report,
            "back_url": reverse(f"{self.admin_site.name}:contests_contest_changelist"),
        })

    # =====================================================
    # SAVE
    # =====================================================

    @transaction.atomic
    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        if request.method == "POST" and object_id is not None:
            obj = self.get_object(request, unquote(object_id))
            if obj is not None:
                Contest.objects.select_for_update().get(pk=obj.pk)
        return super().changeform_view(request, object_id, form_url, extra_context)

    @transaction.atomic
    def save_formset(self, request, form, formset, change):
        lock_draft_contest(form.instance.pk)
        return super().save_formset(request, form, formset, change)

    @transaction.atomic
    def delete_model(self, request, obj):
        lock_draft_contest(obj.pk)
        return super().delete_model(request, obj)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
            return super().save_model(request, obj, form, change)
        locked = Contest.objects.select_for_update().get(pk=obj.pk)
        if locked.status == Contest.Status.CANCELED:
            allowed = {"cover_image"}
        elif locked.status != Contest.Status.DRAFT:
            allowed = {"cover_image", "is_featured"}
        else:
            allowed = {"title", "slug", "contest_type", "cover_image", "is_featured",
                       "starts_at", "ends_at", "draw_at", "minimum_score_percentage"}
        fields = allowed.intersection(form.changed_data)
        if fields:
            obj.save(update_fields=sorted(fields | {"updated_at"}))
        obj.refresh_from_db()

    # =====================================================
    # DISPLAY AND STATISTICS
    # =====================================================

    @admin.display(
        boolean=True,
        description="Open",
    )
    def open_status(self, obj):

        if not obj.pk:
            return False

        return obj.is_open

    @admin.display(description="Questions")
    def questions_count(self, obj):

        if not obj.pk:
            return 0

        return obj.questions.count()

    @admin.display(description="Participants")
    def participants_count(self, obj):

        if not obj.pk:
            return 0

        return obj.participations.count()

    @admin.display(description="Eligible participants")
    def eligible_participants_count(self, obj):

        if not obj.pk:
            return 0

        return obj.participations.filter(
            is_eligible=True,
        ).count()

    # =====================================================
    # VALIDATE CONTESTS
    # =====================================================

    @admin.action(
        description="Validate selected contests",
        permissions=["change"],
    )
    def validate_selected_contests(
        self,
        request,
        queryset,
    ):

        for contest in queryset:

            if not self.has_change_permission(
                request,
                contest,
            ):
                self.message_user(
                    request,
                    f"{contest.title}: permission denied.",
                    level=messages.ERROR,
                )
                continue

            try:

                validate_contest_for_publication(
                    contest
                )

            except ValidationError as exc:

                for error in exc.messages:

                    self.message_user(
                        request,
                        f"{contest.title}: {error}",
                        level=messages.ERROR,
                    )

            else:

                self.message_user(
                    request,
                    (
                        f"{contest.title}: "
                        "ready for publication."
                    ),
                    level=messages.SUCCESS,
                )

    # =====================================================
    # PUBLISH CONTESTS
    # =====================================================

    @admin.action(
        description="Publish selected contests",
        permissions=["change"],
    )
    def publish_selected_contests(
        self,
        request,
        queryset,
    ):

        for contest in queryset:

            if not self.has_change_permission(
                request,
                contest,
            ):
                self.message_user(
                    request,
                    f"{contest.title}: permission denied.",
                    level=messages.ERROR,
                )
                continue

            try:

                published_contest = publish_contest(
                    contest_id=contest.pk,
                )

            except ValidationError as exc:

                for error in exc.messages:

                    self.message_user(
                        request,
                        f"{contest.title}: {error}",
                        level=messages.ERROR,
                    )

            else:

                self.message_user(
                    request,
                    (
                        f"{published_contest.title}: "
                        "successfully published."
                    ),
                    level=messages.SUCCESS,
                )
                
    # =====================================================
    # CLOSE CONTESTS
    # =====================================================

    @admin.action(
        description="Close selected contests",
        permissions=["change"],
    )
    def close_selected_contests(self, request, queryset):

        for contest in queryset:

            if not self.has_change_permission(request, contest):
                self.message_user(
                    request,
                    f"{contest.title}: permission denied.",
                    level=messages.ERROR,
                )
                continue

            try:
                closed_contest = close_contest(
                    contest_id=contest.pk,
                )

            except ValidationError as exc:
                for error in exc.messages:
                    self.message_user(
                        request,
                        f"{contest.title}: {error}",
                        level=messages.ERROR,
                    )

            else:
                self.message_user(
                    request,
                    f"{closed_contest.title}: closed or already closed.",
                    level=messages.SUCCESS,
                )

    # =====================================================
    # PERFORM CONTEST DRAWS
    # =====================================================

    @admin.action(
        description="Perform draw for selected contests",
        permissions=["draw"],
    )
    def perform_selected_contest_draws(self, request, queryset):
        for contest in queryset:
            if not self.has_change_permission(request, contest):
                self.message_user(
                    request, f"{contest.title}: permission denied.",
                    level=messages.ERROR,
                )
                continue

            try:
                draw = perform_contest_draw(
                    contest_id=contest.pk,
                    performed_by=request.user,
                )
            except ValidationError as exc:
                for error in exc.messages:
                    self.message_user(
                        request, f"{contest.title}: {error}",
                        level=messages.ERROR,
                    )
            else:
                self.message_user(
                    request,
                    f"{contest.title}: draw #{draw.pk} completed. "
                    f"{draw.winners_count} winner(s) selected; not published.",
                    level=messages.SUCCESS,
                )

    def has_draw_permission(self, request):
        return (
            request.user.is_active
            and request.user.is_staff
            and self.has_change_permission(request)
            and request.user.has_perm("contests.add_contestdraw")
            and request.user.has_perm("contests.add_winner")
        )

    # =====================================================
    # DUPLICATE CONTESTS
    # =====================================================

    @admin.action(
        description="Duplicate selected contests",
        permissions=["add"],
    )
    def duplicate_selected_contests(
        self,
        request,
        queryset,
    ):

        if not self.has_add_permission(request):

            self.message_user(
                request,
                "You do not have permission to create contests.",
                level=messages.ERROR,
            )

            return

        for contest in queryset:

            if not self.has_view_permission(
                request,
                contest,
            ):

                self.message_user(
                    request,
                    f"{contest.title}: permission denied.",
                    level=messages.ERROR,
                )

                continue

            try:

                new_contest = duplicate_contest(
                    contest_id=contest.pk,
                    created_by=request.user,
                )

            except ValidationError as exc:

                for error in exc.messages:

                    self.message_user(
                        request,
                        f"{contest.title}: {error}",
                        level=messages.ERROR,
                    )

            else:

                self.message_user(
                    request,
                    (
                        f"{new_contest.title}: "
                        "successfully created as draft."
                    ),
                    level=messages.SUCCESS,
                )                

    # =====================================================
    # PERMISSIONS
    # =====================================================

    def has_delete_permission(self, request, obj=None):

        if obj and obj.status != Contest.Status.DRAFT:
            return False

        return super().has_delete_permission(
            request,
            obj,
        )

    def get_actions(self, request):

        actions = super().get_actions(request)

        actions.pop("delete_selected", None)

        return actions

    def get_readonly_fields(self, request, obj=None):

        fields = list(self.readonly_fields)

        if obj and obj.status != Contest.Status.DRAFT:

            fields.extend([
                "title",
                "slug",
                "contest_type",
                "starts_at",
                "ends_at",
                "draw_at",
                "minimum_score_percentage",
            ])

        if obj and obj.status == Contest.Status.CANCELED:
            fields.append("is_featured")

        return fields

    def get_prepopulated_fields(
        self,
        request,
        obj=None,
    ):

        if obj and obj.status != Contest.Status.DRAFT:
            return {}

        return super().get_prepopulated_fields(
            request,
            obj,
        )

    def get_inline_instances(
        self,
        request,
        obj=None,
    ):

        if obj and obj.status != Contest.Status.DRAFT:
            return []

        return super().get_inline_instances(
            request,
            obj,
        )


# =========================================================
# PRIZE ADMIN
# =========================================================

@admin.register(Prize)
class PrizeAdmin(DraftContestChildAdminMixin, admin.ModelAdmin):

    list_display = (
        "name",
        "contest",
        "sponsor",
        "quantity",
        "estimated_value",
        "display_order",
    )

    list_filter = (
        "contest",
        "sponsor",
    )

    search_fields = (
        "name",
        "contest__title",
        "sponsor__name",
    )

    autocomplete_fields = (
        "contest",
        "sponsor",
    )

    list_select_related = (
        "contest",
        "sponsor",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    inlines = [
        PrizeTranslationInline,
    ]

    def has_change_permission(self, request, obj=None):

        if obj and obj.contest.status != Contest.Status.DRAFT:
            return False

        return super().has_change_permission(
            request,
            obj,
        )

    def has_delete_permission(self, request, obj=None):

        if obj and obj.contest.status != Contest.Status.DRAFT:
            return False

        return super().has_delete_permission(
            request,
            obj,
        )

    def get_actions(self, request):

        actions = super().get_actions(request)

        actions.pop("delete_selected", None)

        return actions


# =========================================================
# QUESTION ADMIN
# =========================================================

@admin.register(Question)
class QuestionAdmin(DraftContestChildAdminMixin, admin.ModelAdmin):

    form = QuestionAdminForm

    list_display = (
        "short_text",
        "contest",
        "points",
        "display_order",
        "choices_count",
        "has_correct_answer",
        "has_rw_translation",
        "choices_translated",
    )

    list_filter = (
        "contest",
    )

    search_fields = (
        "text",
        "contest__title",
        "translations__text",
    )

    autocomplete_fields = (
        "contest",
    )

    list_select_related = (
        "contest",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    inlines = [
        ChoiceInline,
    ]

    fieldsets = (
        (
            "Contest",
            {
                "fields": (
                    "contest",
                ),
            },
        ),
        (
            "English content",
            {
                "fields": (
                    "text",
                    "explanation",
                ),
            },
        ),
        (
            "Kinyarwanda content",
            {
                "fields": (
                    "text_rw",
                    "explanation_rw",
                ),
            },
        ),
        (
            "Media",
            {
                "fields": (
                    "image",
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Scoring",
            {
                "fields": (
                    "points",
                    "display_order",
                ),
            },
        ),
        (
            "System information",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
                "classes": ("collapse",),
            },
        ),
    )

    # =====================================================
    # SAVE QUESTION AND TRANSLATIONS
    # =====================================================

    @transaction.atomic
    def save_model(self, request, obj, form, change):

        super().save_model(
            request,
            obj,
            form,
            change,
        )

        form.save_translations()

    # =====================================================
    # SAVE CHOICES AND TRANSLATIONS
    # =====================================================

    @transaction.atomic
    def save_formset(self, request, form, formset, change):

        if formset.model is not Choice:

            return super().save_formset(
                request,
                form,
                formset,
                change,
            )

        self.lock_existing_parent(form.instance)

        # Serialize answer updates for this question.
        Question.objects.select_for_update().get(
            pk=form.instance.pk,
        )

        instances = formset.save(commit=False)

        # Identify the selected correct answer.
        correct_form = next(
            (
                choice_form
                for choice_form in formset.forms
                if choice_form.cleaned_data
                and not choice_form.cleaned_data.get("DELETE")
                and choice_form.cleaned_data.get("is_correct")
            ),
            None,
        )

        correct_choice_id = (
            correct_form.instance.pk
            if correct_form
            else None
        )

        # Disable the previous correct answer before
        # saving the new one.
        previous_correct_choices = Choice.objects.filter(
            question=form.instance,
            is_correct=True,
        )

        if correct_choice_id:

            previous_correct_choices = (
                previous_correct_choices.exclude(
                    pk=correct_choice_id,
                )
            )

        previous_correct_choices.update(
            is_correct=False,
        )

        # Delete removed choices.
        for deleted_object in formset.deleted_objects:
            deleted_object.delete()

        # Save new or modified choices.
        for instance in instances:
            instance.save()

        formset.save_m2m()

        # Save both EN and RW translations.
        for choice_form in formset.forms:

            if not choice_form.cleaned_data:
                continue

            if choice_form.cleaned_data.get("DELETE"):
                continue

            if not choice_form.instance.pk:
                continue

            choice_form.save_translations()

    # =====================================================
    # LIST DISPLAY
    # =====================================================

    @admin.display(description="Question")
    def short_text(self, obj):

        if len(obj.text) > 80:
            return f"{obj.text[:80]}..."

        return obj.text

    @admin.display(description="Choices")
    def choices_count(self, obj):

        return obj.choices.count()

    @admin.display(
        boolean=True,
        description="Valid correct answer",
    )
    def has_correct_answer(self, obj):

        return obj.choices.filter(
            is_correct=True,
        ).count() == 1

    @admin.display(
        boolean=True,
        description="Kinyarwanda",
    )
    def has_rw_translation(self, obj):

        return obj.translations.filter(
            language="rw",
        ).exclude(
            text="",
        ).exists()

    @admin.display(
        boolean=True,
        description="Choices translated",
    )
    def choices_translated(self, obj):

        choices = obj.choices.all()

        if not choices.exists():
            return False

        for choice in choices:

            languages = set(
                choice.translations.exclude(
                    text="",
                ).values_list(
                    "language",
                    flat=True,
                )
            )

            if not {"en", "rw"}.issubset(languages):
                return False

        return True

    # =====================================================
    # PERMISSIONS
    # =====================================================

    def has_change_permission(self, request, obj=None):

        if obj and obj.contest.status != Contest.Status.DRAFT:
            return False

        return super().has_change_permission(
            request,
            obj,
        )

    def has_delete_permission(self, request, obj=None):

        if obj and obj.contest.status != Contest.Status.DRAFT:
            return False

        return super().has_delete_permission(
            request,
            obj,
        )

    def get_actions(self, request):

        actions = super().get_actions(request)

        actions.pop("delete_selected", None)

        return actions


# =========================================================
# READ-ONLY ADMIN
# =========================================================

class ReadOnlyAdmin(admin.ModelAdmin):

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        return {}


# =========================================================
# CHOICE ADMIN
# =========================================================

@admin.register(Choice)
class ChoiceAdmin(ReadOnlyAdmin):

    list_display = (
        "text",
        "text_kinyarwanda",
        "question",
        "is_correct",
        "display_order",
    )

    list_filter = (
        "is_correct",
        "question__contest",
    )

    search_fields = (
        "text",
        "question__text",
        "translations__text",
    )

    list_select_related = (
        "question__contest",
    )

    readonly_fields = (
        "question",
        "text",
        "text_kinyarwanda",
        "is_correct",
        "display_order",
        "created_at",
        "updated_at",
    )

    @admin.display(description="Kinyarwanda")
    def text_kinyarwanda(self, obj):

        translation = obj.translations.filter(
            language="rw",
        ).first()

        if translation:
            return translation.text

        return "—"


# =========================================================
# PARTICIPATION ADMIN
# =========================================================

@admin.register(Participation)
class ParticipationAdmin(ReadOnlyAdmin):

    list_display = (
        "user",
        "contest",
        "score",
        "maximum_score",
        "score_percentage",
        "is_eligible",
        "submitted_at",
    )

    list_filter = (
        "contest",
        "is_eligible",
        "accepted_rules",
        "submitted_at",
    )

    search_fields = (
        "user__email",
        "user__full_name",
        "contest__title",
    )

    list_select_related = (
        "user",
        "contest",
    )

    readonly_fields = (
        "contest",
        "user",
        "score",
        "maximum_score",
        "score_percentage",
        "is_eligible",
        "accepted_rules",
        "submitted_at",
        "created_at",
        "updated_at",
    )

    date_hierarchy = "submitted_at"

    inlines = [
        ParticipationAnswerInline,
    ]


# =========================================================
# CONTEST DRAW ADMIN
# =========================================================

@admin.register(ContestDraw)
class ContestDrawAdmin(ReadOnlyAdmin):

    list_display = (
        "id",
        "contest",
        "eligible_participants_count",
        "winners_count",
        "performed_by",
        "performed_at",
    )

    list_filter = (
        "contest",
        "performed_at",
    )

    search_fields = (
        "contest__title",
        "performed_by__email",
    )

    list_select_related = (
        "contest",
        "performed_by",
    )

    readonly_fields = (
        "contest",
        "performed_by",
        "eligible_participants_count",
        "winners_count",
        "performed_at",
        "notes",
        "audit_data",
        "created_at",
        "updated_at",
    )

    inlines = [
        WinnerInline,
    ]


# =========================================================
# WINNER ADMIN
# =========================================================

@admin.register(Winner)
class WinnerAdmin(ReadOnlyAdmin):

    actions = (
        "contact_selected_winners",
        "confirm_selected_winners",
        "publish_selected_winners",
        "deliver_selected_prizes",
        "unpublish_selected_winners",
        "disqualify_selected_winners",
        "perform_selected_replacement_draw",
    )

    def has_manage_permission(self, request):
        return (
            request.user.is_active
            and request.user.is_staff
            and request.user.has_perm("contests.change_winner")
        )

    def has_replacement_permission(self, request):
        return self.has_manage_permission(request) and request.user.has_perms((
            "contests.change_contest",
            "contests.change_contestdraw",
            "contests.add_winner",
        ))

    @admin.action(
        description="Perform replacement draw",
        permissions=["replacement"],
    )
    def perform_selected_replacement_draw(self, request, queryset):
        if not self.has_replacement_permission(request):
            self.message_user(request, "Permission denied.", messages.ERROR)
            return

        if queryset.count() != 1 or request.POST.get("select_across") == "1":
            self.message_user(
                request, "Select exactly one disqualified winner.", messages.ERROR,
            )
            return

        winner = queryset.first()
        if winner.status != Winner.Status.DISQUALIFIED:
            self.message_user(
                request, "Only disqualified winners can be replaced.", messages.ERROR,
            )
            return

        class ReplacementForm(forms.Form):
            reason = forms.CharField(max_length=2000, widget=forms.Textarea)

        form = ReplacementForm(request.POST if "apply" in request.POST else None)
        if "apply" in request.POST and form.is_valid():
            try:
                new_winner = perform_replacement_draw(
                    winner_id=winner.pk,
                    operator=request.user,
                    reason=form.cleaned_data["reason"],
                )
            except ValidationError as exc:
                self.message_user(request, "; ".join(exc.messages), messages.ERROR)
            else:
                self.message_user(
                    request,
                    f"Winner #{winner.pk} replaced by winner #{new_winner.pk}. "
                    "The replacement is not published.",
                    messages.SUCCESS,
                )
            return None

        return TemplateResponse(request, "admin/contests/winner/confirm_action.html", {
            **self.admin_site.each_context(request),
            "title": "Perform replacement draw",
            "opts": self.model._meta,
            "form": form,
            "winners": [winner],
            "action": "perform_selected_replacement_draw",
            "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
        })

    def get_actions(self, request):
        # Bypass ReadOnlyAdmin.get_actions, but retain read-only forms.
        actions = admin.ModelAdmin.get_actions(self, request)
        actions.pop("delete_selected", None)
        return actions

    def _run_winner_action(self, request, queryset, service, **kwargs):
        if not self.has_manage_permission(request):
            self.message_user(request, "Permission denied.", messages.ERROR)
            return
        for winner in queryset:
            try:
                service(winner_id=winner.pk, operator=request.user, **kwargs)
            except ValidationError as exc:
                self.message_user(
                    request, f"Winner #{winner.pk}: {'; '.join(exc.messages)}",
                    messages.ERROR,
                )
            else:
                self.message_user(
                    request, f"Winner #{winner.pk}: operation completed.",
                    messages.SUCCESS,
                )

    def _confirm_action(self, request, queryset, *, action, title, service,
                        require_reason=False, require_consent=False):
        if not self.has_manage_permission(request):
            self.message_user(request, "Permission denied.", messages.ERROR)
            return

        class ConfirmationForm(forms.Form):
            if require_reason:
                reason = forms.CharField(max_length=2000, widget=forms.Textarea)
            if require_consent:
                consent = forms.BooleanField(
                    label="I confirm that every selected winner has agreed to public publication."
                )

        form = ConfirmationForm(request.POST if "apply" in request.POST else None)
        if "apply" in request.POST and form.is_valid():
            kwargs = {}
            if require_reason:
                kwargs["reason"] = form.cleaned_data["reason"]
            self._run_winner_action(request, queryset, service, **kwargs)
            return None

        return TemplateResponse(request, "admin/contests/winner/confirm_action.html", {
            **self.admin_site.each_context(request),
            "title": title,
            "opts": self.model._meta,
            "form": form,
            "winners": list(queryset),
            "action": action,
            "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
        })

    @admin.action(description="Mark selected winners as contacted", permissions=["manage"])
    def contact_selected_winners(self, request, queryset):
        self._run_winner_action(request, queryset, mark_winner_contacted)

    @admin.action(description="Confirm selected winners", permissions=["manage"])
    def confirm_selected_winners(self, request, queryset):
        self._run_winner_action(request, queryset, confirm_winner)

    @admin.action(description="Mark prizes as delivered", permissions=["manage"])
    def deliver_selected_prizes(self, request, queryset):
        self._run_winner_action(request, queryset, mark_winner_delivered)

    @admin.action(description="Publish selected winners", permissions=["manage"])
    def publish_selected_winners(self, request, queryset):
        return self._confirm_action(
            request, queryset, action="publish_selected_winners",
            title="Publish selected winners", service=publish_winner,
            require_consent=True,
        )

    @admin.action(description="Unpublish selected winners", permissions=["manage"])
    def unpublish_selected_winners(self, request, queryset):
        return self._confirm_action(
            request, queryset, action="unpublish_selected_winners",
            title="Unpublish selected winners", service=unpublish_winner,
            require_reason=True,
        )

    @admin.action(description="Disqualify selected winners", permissions=["manage"])
    def disqualify_selected_winners(self, request, queryset):
        return self._confirm_action(
            request, queryset, action="disqualify_selected_winners",
            title="Disqualify selected winners", service=disqualify_winner,
            require_reason=True,
        )

    list_display = (
        "winner_name",
        "contest_name",
        "prize",
        "status",
        "is_published",
        "created_at",
    )

    list_filter = (
        "status",
        "is_published",
        "draw__contest",
    )

    search_fields = (
        "participation__user__full_name",
        "participation__user__email",
        "draw__contest__title",
        "prize__name",
    )

    list_select_related = (
        "participation__user",
        "draw__contest",
        "prize",
    )

    readonly_fields = (
        "draw",
        "participation",
        "prize",
        "status",
        "is_published",
        "published_at",
        "delivered_at",
        "notes",
        "created_at",
        "updated_at",
    )

    @admin.display(
        description="Winner",
        ordering="participation__user__full_name",
    )
    def winner_name(self, obj):

        return obj.participation.user.full_name

    @admin.display(
        description="Contest",
        ordering="draw__contest__title",
    )
    def contest_name(self, obj):

        return obj.draw.contest.title


# =========================================================
# MARKETING EVENTS ADMIN
# =========================================================

@admin.register(ContestEvent)
class ContestEventAdmin(ReadOnlyAdmin):

    list_display = (
        "contest",
        "event_type",
        "sponsor",
        "user",
        "created_at",
    )

    list_filter = (
        "event_type",
        "contest",
        "sponsor",
        "created_at",
    )

    search_fields = (
        "contest__title",
        "sponsor__name",
        "user__email",
        "session_key",
    )

    list_select_related = (
        "contest",
        "sponsor",
        "user",
    )

    readonly_fields = (
        "contest",
        "event_type",
        "user",
        "sponsor",
        "session_key",
        "created_at",
    )

    date_hierarchy = "created_at"

    list_per_page = 50

# =========================================================
# CONTEST NOTIFICATION JOB ADMIN
# =========================================================

@admin.register(ContestNotificationJob)
class ContestNotificationJobAdmin(ReadOnlyAdmin):

    list_display = (
        "id", "contest", "job_type", "status", "processed_count",
        "created_count", "existing_count", "skipped_count",
        "consecutive_failures", "next_attempt_at", "completed_at",
    )
    list_filter = ("status", "job_type", "created_at")
    search_fields = ("contest__title", "contest__slug", "last_error")
    list_select_related = ("contest",)
    ordering = ("-created_at", "-pk")
    date_hierarchy = "created_at"
    list_per_page = 50
    actions = ("retry_failed_jobs",)

    readonly_fields = (
        "contest", "job_type", "status", "last_participation_id",
        "processed_count", "created_count", "existing_count", "skipped_count",
        "attempts", "consecutive_failures", "last_error", "next_attempt_at",
        "started_at", "completed_at", "created_at", "updated_at",
    )
    fieldsets = (
        ("Job information", {"fields": ("contest", "job_type", "status")}),
        ("Progress", {"fields": (
            "last_participation_id", "processed_count", "created_count",
            "existing_count", "skipped_count",
        )}),
        ("Retry information", {"fields": (
            "attempts", "consecutive_failures", "last_error", "next_attempt_at",
        )}),
        ("System information", {"fields": (
            "started_at", "completed_at", "created_at", "updated_at",
        )}),
    )

    def has_retry_permission(self, request):
        user = request.user
        return (
            user.is_authenticated and user.is_active and user.is_staff
            and user.has_perms((
                "contests.view_contestnotificationjob",
                "contests.change_contestnotificationjob",
            ))
        )

    def get_actions(self, request):
        actions = admin.ModelAdmin.get_actions(self, request)
        return {name: action for name, action in actions.items()
                if name == "retry_failed_jobs"}

    @admin.action(description="Schedule immediate retry for failed jobs",
                  permissions=["retry"])
    def retry_failed_jobs(self, request, queryset):
        if not self.has_retry_permission(request):
            raise PermissionDenied
        if request.POST.get("select_across") == "1":
            self.message_user(request, "Select individual jobs only.", messages.ERROR)
            return
        ids = list(queryset.order_by("pk").values_list("pk", flat=True)[:101])
        if len(ids) > 100:
            self.message_user(request, "Select at most 100 jobs.", messages.ERROR)
            return
        retried = skipped = 0
        for job_id in ids:
            with transaction.atomic():
                job = (self.get_queryset(request).select_for_update()
                       .filter(pk=job_id).first())
                if job is None or job.status != ContestNotificationJob.Status.FAILED:
                    skipped += 1
                    continue
                if not self.has_view_permission(request, job):
                    raise PermissionDenied
                job.next_attempt_at = timezone.now()
                job.save(update_fields=["next_attempt_at", "updated_at"])
                self.log_change(request, job, "Requested immediate notification job retry.")
                retried += 1
        self.message_user(
            request,
            f"{retried} job(s) made eligible for retry; {skipped} skipped. "
            "The dispatcher must be enabled to process them.",
            messages.SUCCESS if retried else messages.WARNING,
        )
