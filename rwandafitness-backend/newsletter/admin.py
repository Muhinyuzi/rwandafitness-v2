import logging

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.utils import unquote
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from .models import (
    Subscriber,
    NewsletterCampaign,
    NewsletterDelivery,
)

from .forms import (
    SendTestEmailForm,
    SendNowForm,
    ScheduleCampaignForm,
    NewsletterCampaignForm,
)

from .campaign_services import (
    CampaignError,
    send_test_email,
    prepare_campaign,
    authorize_campaign,
    sanitize_campaign_html,
)

from .services import NewsletterEmailError
from .tasks import enqueue_newsletter_campaign


logger = logging.getLogger(__name__)


# ==========================================================
# SUBSCRIBER ADMIN
# ==========================================================

@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):

    list_display = (
        "email",
        "language",
        "subscription_status",
        "is_confirmed",
        "subscribed_at",
        "confirmed_at",
    )

    list_display_links = ("email",)

    list_filter = (
        "language",
        "is_active",
        "is_confirmed",
        "subscribed_at",
    )

    search_fields = ("email",)

    ordering = ("-subscribed_at",)

    date_hierarchy = "subscribed_at"

    list_per_page = 50

    readonly_fields = (
        "is_active",
        "is_confirmed",
        "confirmation_sent_at",
        "subscribed_at",
        "confirmed_at",
        "unsubscribed_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Subscriber Information",
            {
                "fields": (
                    "email",
                    "language",
                ),
            },
        ),
        (
            "Subscription Status",
            {
                "fields": (
                    "is_active",
                    "is_confirmed",
                ),
            },
        ),
        (
            "Subscription History",
            {
                "fields": (
                    "subscribed_at",
                    "confirmation_sent_at",
                    "confirmed_at",
                    "unsubscribed_at",
                    "updated_at",
                ),
            },
        ),
    )

    actions = (
        "unsubscribe_selected",
    )

    # ==================================================
    # SUBSCRIPTION STATUS
    # ==================================================

    @admin.display(description="Status")
    def subscription_status(self, obj):
        if obj.can_receive_newsletter:
            return "Active"

        if not obj.is_confirmed and obj.confirmation_sent_at:
            return "Pending confirmation"

        if obj.unsubscribed_at:
            return "Unsubscribed"

        return "Pending confirmation"

    # ==================================================
    # UNSUBSCRIBE SELECTED SUBSCRIBERS
    # ==================================================

    @admin.action(
        description="Unsubscribe selected subscribers",
        permissions=["change"],
    )
    def unsubscribe_selected(self, request, queryset):
        count = 0

        subscriber_ids = list(
            queryset.values_list("pk", flat=True)
        )

        for subscriber_id in subscriber_ids:
            with transaction.atomic():
                subscriber = (
                    Subscriber.objects
                    .select_for_update()
                    .filter(pk=subscriber_id)
                    .first()
                )

                if subscriber is None:
                    continue

                if (
                    subscriber.is_active
                    or not subscriber.unsubscribed_at
                    or subscriber.confirmation_sent_at is not None
                ):
                    subscriber.unsubscribe()
                    count += 1

        self.message_user(
            request,
            f"{count} subscriber(s) unsubscribed successfully.",
            level=messages.SUCCESS,
        )

    # ==================================================
    # PERMISSIONS
    # ==================================================

    def has_add_permission(self, request):
        return False

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(
            request,
            obj,
        )

        if obj:
            return (*fields, "email")

        return fields

    # ==================================================
    # SAFE SUBSCRIBER UPDATE
    # ==================================================

    def save_model(self, request, obj, form, change):
        if not change:
            return super().save_model(
                request,
                obj,
                form,
                change,
            )

        with transaction.atomic():
            subscriber = (
                Subscriber.objects
                .select_for_update()
                .get(pk=obj.pk)
            )

            # Preserve subscription status and tokens.
            if subscriber.language != obj.language:
                subscriber.language = obj.language

                subscriber.save(
                    update_fields=[
                        "language",
                        "updated_at",
                    ]
                )

            obj.refresh_from_db()


# ==========================================================
# NEWSLETTER CAMPAIGN ADMIN
# ==========================================================

@admin.register(NewsletterCampaign)
class NewsletterCampaignAdmin(admin.ModelAdmin):

    form = NewsletterCampaignForm

    # ==================================================
    # CUSTOM TEMPLATE
    # ==================================================

    change_form_template = (
        "admin/newsletter/newslettercampaign/change_form.html"
    )

    # ==================================================
    # LIST DISPLAY
    # ==================================================

    list_display = (
        "title",
        "language",
        "audience",
        "status",
        "recipient_total",
        "sent_total",
        "failed_total",
        "scheduled_at",
        "created_at",
    )

    list_display_links = (
        "title",
    )

    # ==================================================
    # FILTERS AND SEARCH
    # ==================================================

    list_filter = (
        "status",
        "language",
        "audience",
        "scheduled_at",
        "created_at",
    )

    search_fields = (
        "title",
        "subject",
        "preview_text",
    )

    ordering = (
        "-created_at",
    )

    date_hierarchy = "created_at"

    list_per_page = 25

    # ==================================================
    # READ-ONLY FIELDS
    # ==================================================

    readonly_fields = (
        "status",
        "eligible_subscriber_count",
        "recipient_total",
        "sent_total",
        "failed_total",
        "pending_total",
        "sending_total",
        "skipped_total",
        "uncertain_total",
        "delivery_success_rate",
        "test_sent_at",
        "test_sent_to",
        "scheduled_at",
        "authorized_at",
        "authorized_by",
        "queued_at",
        "started_at",
        "completed_at",
        "created_at",
        "updated_at",
    )

    # ==================================================
    # FORM ORGANIZATION
    # ==================================================

    fieldsets = (
        (
            "Campaign Information",
            {
                "fields": (
                    "title",
                    "subject",
                    "preview_text",
                    "language",
                    "status",
                ),
            },
        ),
        (
            "Newsletter Content",
            {
                "fields": (
                    "content",
                ),
            },
        ),
        (
            "Audience",
            {
                "fields": (
                    "audience",
                    "selected_subscribers",
                    "eligible_subscriber_count",
                ),
                "description": (
                    "Choose an audience or select custom recipients. "
                    "Only active and confirmed subscribers matching "
                    "the campaign language are eligible. "
                    "Bilingual campaigns include both English "
                    "and Kinyarwanda subscribers. "
                    "Save the campaign to refresh the recipient count."
                ),
            },
        ),
        (
            "Scheduling",
            {
                "fields": (
                    "scheduled_at",
                    "authorized_at",
                    "authorized_by",
                    "queued_at",
                    "started_at",
                    "completed_at",
                ),
            },
        ),
        (
            "Test Email",
            {
                "fields": (
                    "test_sent_to",
                    "test_sent_at",
                ),
                "description": (
                    "Save the campaign and send a successful "
                    "test email before preparing the campaign."
                ),
            },
        ),
        (
            "Delivery Statistics",
            {
                "fields": (
                    "recipient_total",
                    "sent_total",
                    "failed_total",
                    "pending_total",
                    "sending_total",
                    "skipped_total",
                    "uncertain_total",
                    "delivery_success_rate",
                ),
            },
        ),
        (
            "Campaign History",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
                "classes": (
                    "collapse",
                ),
            },
        ),
    )

    # ==================================================
    # CUSTOM ADMIN URLS
    # ==================================================

    def get_urls(self):
        urls = super().get_urls()

        custom_urls = [
            path(
                "<path:object_id>/send-test-email/",
                self.admin_site.admin_view(
                    self.send_test_email_view
                ),
                name=(
                    "newsletter_newslettercampaign_send_test"
                ),
            ),
            path(
                "<path:object_id>/prepare-campaign/",
                self.admin_site.admin_view(
                    self.prepare_campaign_view
                ),
                name=(
                    "newsletter_newslettercampaign_prepare"
                ),
            ),
        ]

        custom_urls += [
            path(
                "<path:object_id>/send-now/",
                self.admin_site.admin_view(self.send_now_view),
                name="newsletter_newslettercampaign_send_now",
            ),
            path(
                "<path:object_id>/schedule-campaign/",
                self.admin_site.admin_view(self.schedule_campaign_view),
                name="newsletter_newslettercampaign_schedule",
            ),
        ]

        return custom_urls + urls

    # ==================================================
    # CAMPAIGN CHANGE URL
    # ==================================================

    def get_campaign_change_url(self, campaign):
        return reverse(
            "admin:newsletter_newslettercampaign_change",
            args=[campaign.pk],
            current_app=self.admin_site.name,
        )

    # ==================================================
    # SEND TEST EMAIL VIEW
    # ==================================================

    def send_test_email_view(self, request, object_id):
        campaign = self.get_object(
            request,
            unquote(object_id),
        )

        if campaign is None:
            raise Http404(
                "Newsletter campaign not found."
            )

        if not self.has_change_permission(
            request,
            campaign,
        ):
            raise PermissionDenied

        request.current_app = self.admin_site.name

        change_url = self.get_campaign_change_url(
            campaign,
        )

        if campaign.status != NewsletterCampaign.Status.DRAFT:
            self.message_user(
                request,
                "Only draft campaigns can send test emails.",
                level=messages.WARNING,
            )

            return redirect(change_url)

        if request.method == "POST":
            form = SendTestEmailForm(request.POST)

            if form.is_valid():
                recipient_email = form.cleaned_data[
                    "recipient_email"
                ]

                try:
                    campaign.refresh_from_db()

                    send_test_email(
                        campaign=campaign,
                        recipient_email=recipient_email,
                    )

                except (
                    CampaignError,
                    NewsletterEmailError,
                ) as exc:
                    form.add_error(
                        None,
                        str(exc),
                    )

                except NewsletterCampaign.DoesNotExist:
                    raise Http404(
                        "Newsletter campaign not found."
                    )

                else:
                    self.message_user(
                        request,
                        (
                            "Test email sent successfully to "
                            f"{recipient_email}."
                        ),
                        level=messages.SUCCESS,
                    )

                    return redirect(change_url)

        else:
            initial_email = (
                campaign.test_sent_to
                or request.user.email
                or ""
            )

            form = SendTestEmailForm(
                initial={
                    "recipient_email": initial_email,
                }
            )

        context = {
            **self.admin_site.each_context(request),
            "title": "Send test email",
            "opts": self.model._meta,
            "original": campaign,
            "campaign": campaign,
            "form": form,
            "change_url": change_url,
            "has_view_permission": self.has_view_permission(
                request,
                campaign,
            ),
            "has_change_permission": True,
        }

        return TemplateResponse(
            request,
            (
                "admin/newsletter/newslettercampaign/"
                "send_test_email.html"
            ),
            context,
        )

    # ==================================================
    # PREPARE CAMPAIGN VIEW
    # ==================================================

    def prepare_campaign_view(self, request, object_id):
        campaign = self.get_object(
            request,
            unquote(object_id),
        )

        if campaign is None:
            raise Http404(
                "Newsletter campaign not found."
            )

        # Check the user's underlying change permission.
        if not super().has_change_permission(
            request,
            campaign,
        ):
            raise PermissionDenied

        request.current_app = self.admin_site.name

        change_url = self.get_campaign_change_url(
            campaign,
        )

        if campaign.status == NewsletterCampaign.Status.READY:
            self.message_user(
                request,
                "This campaign is already prepared.",
                level=messages.INFO,
            )

            return redirect(change_url)

        if campaign.status != NewsletterCampaign.Status.DRAFT:
            self.message_user(
                request,
                "Only draft campaigns can be prepared.",
                level=messages.WARNING,
            )

            return redirect(change_url)

        # Require a successful test email.
        if not campaign.test_sent_at:
            self.message_user(
                request,
                (
                    "Send a successful test email before "
                    "preparing the campaign."
                ),
                level=messages.WARNING,
            )

            return redirect(change_url)

        # Require a new test if the campaign changed.
        if campaign.updated_at > campaign.test_sent_at:
            self.message_user(
                request,
                (
                    "The campaign has changed since the last "
                    "test email. Send a new test email."
                ),
                level=messages.WARNING,
            )

            return redirect(change_url)

        eligible_count = (
            campaign.get_eligible_subscribers().count()
        )

        # Preparation is only performed through POST.
        if request.method == "POST":
            if request.POST.get("confirm") != "yes":
                self.message_user(
                    request,
                    "Campaign preparation was not confirmed.",
                    level=messages.WARNING,
                )

                return redirect(change_url)

            try:
                campaign = prepare_campaign(
                    campaign=campaign,
                )

            except CampaignError as exc:
                self.message_user(
                    request,
                    str(exc),
                    level=messages.ERROR,
                )

                return redirect(change_url)

            recipient_count = (
                campaign.deliveries.count()
            )

            self.message_user(
                request,
                (
                    "Campaign prepared successfully. "
                    f"{recipient_count} recipient(s) added. "
                    "No emails have been sent."
                ),
                level=messages.SUCCESS,
            )

            return redirect(change_url)

        context = {
            **self.admin_site.each_context(request),
            "title": "Prepare campaign",
            "opts": self.model._meta,
            "original": campaign,
            "campaign": campaign,
            "eligible_count": eligible_count,
            "change_url": change_url,
            "has_view_permission": self.has_view_permission(
                request,
                campaign,
            ),
            "has_change_permission": True,
        }

        return TemplateResponse(
            request,
            (
                "admin/newsletter/newslettercampaign/"
                "prepare_campaign.html"
            ),
            context,
        )

    # ==================================================
    # CHANGE FORM CONTEXT
    # ==================================================

    def send_now_view(self, request, object_id):
        return self.authorize_sending_view(
            request, object_id, scheduled=False,
        )

    def schedule_campaign_view(self, request, object_id):
        return self.authorize_sending_view(
            request, object_id, scheduled=True,
        )

    def authorize_sending_view(self, request, object_id, *, scheduled):
        campaign = self.get_object(request, unquote(object_id))
        if campaign is None:
            raise Http404("Newsletter campaign not found.")

        # Content remains read-only; check underlying permission.
        if not super().has_change_permission(request, campaign):
            raise PermissionDenied

        request.current_app = self.admin_site.name
        change_url = self.get_campaign_change_url(campaign)

        if not campaign.can_authorize_sending:
            self.message_user(
                request,
                "This campaign cannot be authorized for sending.",
                level=messages.WARNING,
            )
            return redirect(change_url)

        form_class = ScheduleCampaignForm if scheduled else SendNowForm
        form = form_class(
            request.POST if request.method == "POST" else None,
            campaign=campaign,
        )

        if request.method == "POST" and form.is_valid():
            # Do not store a latent authorization while sending is disabled.
            if not getattr(settings, "NEWSLETTER_SENDING_ENABLED", False):
                form.add_error(None, "Newsletter sending is disabled.")
            else:
                try:
                    with transaction.atomic():
                        campaign = authorize_campaign(
                            campaign=campaign,
                            authorized_by=request.user,
                            scheduled_at=(
                                form.cleaned_data["scheduled_at"]
                                if scheduled else None
                            ),
                        )
                        if not scheduled:
                            transaction.on_commit(
                                lambda pk=campaign.pk: self.enqueue_authorized_campaign(pk)
                            )
                except CampaignError as exc:
                    form.add_error(None, str(exc))
                else:
                    self.message_user(
                        request,
                        "Campaign authorized. "
                        + ("The dispatcher will process it when due."
                           if scheduled else
                           "The dispatcher will reconcile any missing queue job."),
                        level=messages.SUCCESS,
                    )
                    return redirect(change_url)

        context = {
            **self.admin_site.each_context(request),
            "title": "Schedule campaign" if scheduled else "Send now",
            "opts": self.model._meta,
            "original": campaign,
            "campaign": campaign,
            "form": form,
            "scheduled": scheduled,
            "pending_count": campaign.pending_count,
            "change_url": change_url,
            "sending_enabled": getattr(settings, "NEWSLETTER_SENDING_ENABLED", False),
            "has_view_permission": self.has_view_permission(request, campaign),
            "has_change_permission": True,
        }
        return TemplateResponse(
            request,
            "admin/newsletter/newslettercampaign/authorize_campaign.html",
            context,
        )

    @staticmethod
    def enqueue_authorized_campaign(campaign_id):
        try:
            enqueue_newsletter_campaign(campaign_id)
        except Exception:
            # Authorization is already committed. The dispatcher can recover.
            logger.exception(
                "Immediate newsletter enqueue failed: campaign_id=%s",
                campaign_id,
            )

    def change_view(
        self,
        request,
        object_id,
        form_url="",
        extra_context=None,
    ):
        extra_context = dict(
            extra_context or {}
        )

        campaign = self.get_object(
            request,
            unquote(object_id),
        )

        can_send_test = bool(
            campaign
            and campaign.status == NewsletterCampaign.Status.DRAFT
            and self.has_change_permission(
                request,
                campaign,
            )
        )

        can_prepare_campaign = bool(
            can_send_test
            and campaign.test_sent_at
            and campaign.updated_at <= campaign.test_sent_at
        )

        extra_context["can_send_test"] = (
            can_send_test
        )

        extra_context["can_prepare_campaign"] = (
            can_prepare_campaign
        )

        if can_send_test:
            extra_context["send_test_email_url"] = reverse(
                "admin:newsletter_newslettercampaign_send_test",
                args=[campaign.pk],
                current_app=self.admin_site.name,
            )

        if can_prepare_campaign:
            extra_context["prepare_campaign_url"] = reverse(
                "admin:newsletter_newslettercampaign_prepare",
                args=[campaign.pk],
                current_app=self.admin_site.name,
            )

        can_authorize = bool(
            campaign
            and campaign.can_authorize_sending
            and super().has_change_permission(request, campaign)
        )
        extra_context["can_send_now"] = can_authorize
        extra_context["can_schedule_campaign"] = can_authorize
        extra_context["sending_enabled"] = getattr(
            settings, "NEWSLETTER_SENDING_ENABLED", False,
        )
        if can_authorize:
            extra_context["send_now_url"] = reverse(
                "admin:newsletter_newslettercampaign_send_now",
                args=[campaign.pk],
                current_app=self.admin_site.name,
            )
            extra_context["schedule_campaign_url"] = reverse(
                "admin:newsletter_newslettercampaign_schedule",
                args=[campaign.pk],
                current_app=self.admin_site.name,
            )

        return super().change_view(
            request,
            object_id,
            form_url=form_url,
            extra_context=extra_context,
        )

    # ==================================================
    # QUERYSET OPTIMIZATION
    # ==================================================

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        return queryset.annotate(
            _recipient_total=Count(
                "deliveries",
            ),
            _sent_total=Count(
                "deliveries",
                filter=Q(
                    deliveries__status=NewsletterDelivery.Status.SENT
                ),
            ),
            _failed_total=Count(
                "deliveries",
                filter=Q(
                    deliveries__status=NewsletterDelivery.Status.FAILED
                ),
            ),
            _pending_total=Count(
                "deliveries",
                filter=Q(
                    deliveries__status=NewsletterDelivery.Status.PENDING
                ),
            ),
            _sending_total=Count(
                "deliveries",
                filter=Q(
                    deliveries__status=NewsletterDelivery.Status.SENDING
                ),
            ),
            _skipped_total=Count(
                "deliveries",
                filter=Q(
                    deliveries__status=NewsletterDelivery.Status.SKIPPED
                ),
            ),
            _uncertain_total=Count(
                "deliveries",
                filter=Q(
                    deliveries__status=NewsletterDelivery.Status.UNCERTAIN
                ),
            ),
        )

    # ==================================================
    # AUDIENCE
    # ==================================================

    @admin.display(description="Eligible subscribers")
    def eligible_subscriber_count(self, obj):
        if not obj or not obj.pk:
            return (
                "Save the campaign to calculate its audience."
            )

        return obj.get_eligible_subscribers().count()

    # ==================================================
    # DELIVERY STATISTICS
    # ==================================================

    def _get_delivery_count(
        self,
        obj,
        attribute,
        status=None,
    ):
        if not obj or not obj.pk:
            return 0

        if hasattr(obj, attribute):
            return getattr(obj, attribute)

        queryset = obj.deliveries.all()

        if status is not None:
            queryset = queryset.filter(
                status=status,
            )

        return queryset.count()

    @admin.display(
        description="Recipients",
        ordering="_recipient_total",
    )
    def recipient_total(self, obj):
        return self._get_delivery_count(
            obj,
            "_recipient_total",
        )

    @admin.display(
        description="Sent",
        ordering="_sent_total",
    )
    def sent_total(self, obj):
        return self._get_delivery_count(
            obj,
            "_sent_total",
            NewsletterDelivery.Status.SENT,
        )

    @admin.display(
        description="Failed",
        ordering="_failed_total",
    )
    def failed_total(self, obj):
        return self._get_delivery_count(
            obj,
            "_failed_total",
            NewsletterDelivery.Status.FAILED,
        )

    @admin.display(description="Pending")
    def pending_total(self, obj):
        return self._get_delivery_count(
            obj,
            "_pending_total",
            NewsletterDelivery.Status.PENDING,
        )

    @admin.display(description="Sending")
    def sending_total(self, obj):
        return self._get_delivery_count(
            obj,
            "_sending_total",
            NewsletterDelivery.Status.SENDING,
        )

    @admin.display(description="Skipped")
    def skipped_total(self, obj):
        return self._get_delivery_count(
            obj,
            "_skipped_total",
            NewsletterDelivery.Status.SKIPPED,
        )

    @admin.display(description="Uncertain")
    def uncertain_total(self, obj):
        return self._get_delivery_count(
            obj,
            "_uncertain_total",
            NewsletterDelivery.Status.UNCERTAIN,
        )

    @admin.display(description="Success rate")
    def delivery_success_rate(self, obj):
        sent = self.sent_total(obj)
        failed = self.failed_total(obj)

        total = sent + failed

        if total == 0:
            return "—"

        rate = (sent / total) * 100

        return f"{rate:.2f}%"

    # ==================================================
    # SAFE CAMPAIGN UPDATE
    # ==================================================

    def save_model(self, request, obj, form, change):
        if not change:
            return super().save_model(
                request,
                obj,
                form,
                change,
            )

        editable_fields = {
            "title",
            "subject",
            "preview_text",
            "language",
            "audience",
            "content",
        }

        with transaction.atomic():
            try:
                current_campaign = (
                    NewsletterCampaign.objects
                    .select_for_update()
                    .get(pk=obj.pk)
                )

            except NewsletterCampaign.DoesNotExist:
                raise Http404(
                    "Newsletter campaign not found."
                )

            if (
                current_campaign.status
                != NewsletterCampaign.Status.DRAFT
            ):
                raise PermissionDenied(
                    "Only draft campaigns can be modified."
                )

            changed_fields = editable_fields.intersection(
                form.changed_data
            )

            # Avoid invalidating a test when nothing changed.
            if not changed_fields:
                obj.refresh_from_db()
                return

            for field in changed_fields:
                setattr(
                    current_campaign,
                    field,
                    getattr(obj, field),
                )

            # Any saved campaign modification requires
            # a new test before preparation.
            current_campaign.test_sent_at = None
            current_campaign.test_sent_to = ""

            current_campaign.save(
                update_fields=[
                    *sorted(changed_fields),
                    "test_sent_at",
                    "test_sent_to",
                    "updated_at",
                ]
            )

            obj.refresh_from_db()

    # ==================================================
    # SAFE CUSTOM RECIPIENT UPDATE
    # ==================================================

    @transaction.atomic
    def save_related(self, request, form, formsets, change):
        campaign = (
            NewsletterCampaign.objects
            .select_for_update()
            .get(pk=form.instance.pk)
        )

        if not campaign.is_editable:
            raise PermissionDenied(
                "Only draft campaigns can be modified."
            )

        previous_ids = set(
            campaign.selected_subscribers.values_list("pk", flat=True)
        )

        super().save_related(request, form, formsets, change)

        current_ids = set(
            campaign.selected_subscribers.values_list("pk", flat=True)
        )

        # Compare actual saved selections, including automatic clearing
        # when switching away from a custom audience.
        if previous_ids != current_ids:
            campaign.test_sent_at = None
            campaign.test_sent_to = ""
            campaign.save(update_fields=[
                "test_sent_at", "test_sent_to", "updated_at",
            ])
            form.instance.refresh_from_db()

    # ==================================================
    # CAMPAIGN PROTECTION
    # ==================================================

    @admin.display(description="Content")
    def content_preview(self, obj):
        if not obj or not obj.content:
            return "—"

        cleaned_html = sanitize_campaign_html(
            obj.content,
            obj.language,
        )

        return format_html(
            '<div style="max-width: 900px; padding: 20px; '
            'line-height: 1.7; border: 1px solid var(--border-color); '
            'border-radius: 8px; background: var(--body-bg); '
            'color: var(--body-fg); overflow-wrap: anywhere;">{}</div>',
            mark_safe(cleaned_html),
        )

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)

        if not obj or obj.is_editable:
            return fieldsets

        updated_fieldsets = []

        for title, options in fieldsets:
            options = dict(options)

            if title == "Newsletter Content":
                options["fields"] = ("content_preview",)

            updated_fieldsets.append((title, options))

        return tuple(updated_fieldsets)

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(
            request,
            obj,
        )

        if obj and not obj.is_editable:
            return (
                *fields,
                "title",
                "subject",
                "preview_text",
                "language",
                "audience",
                "selected_subscribers",
                "content",
                "content_preview",
            )

        return fields

    def has_change_permission(self, request, obj=None):
        if obj is not None and not obj.is_editable:
            return False

        return super().has_change_permission(
            request,
            obj,
        )

    def has_delete_permission(self, request, obj=None):
        if obj is not None:
            if (
                obj.status
                != NewsletterCampaign.Status.DRAFT
            ):
                return False

            if obj.deliveries.exists():
                return False

        return super().has_delete_permission(
            request,
            obj,
        )

    def get_actions(self, request):
        actions = super().get_actions(request)

        # Prevent bulk deletion of campaign history.
        actions.pop(
            "delete_selected",
            None,
        )

        return actions


# ==========================================================
# NEWSLETTER DELIVERY ADMIN
# ==========================================================

@admin.register(NewsletterDelivery)
class NewsletterDeliveryAdmin(admin.ModelAdmin):

    # ==================================================
    # LIST DISPLAY
    # ==================================================

    list_display = (
        "email",
        "campaign",
        "language",
        "status",
        "attempt_count",
        "provider",
        "sent_at",
        "created_at",
    )

    list_display_links = (
        "email",
    )

    # ==================================================
    # FILTERS AND SEARCH
    # ==================================================

    list_filter = (
        "status",
        "language",
        "provider",
        "created_at",
        "sent_at",
    )

    search_fields = (
        "email",
        "campaign__title",
        "campaign__subject",
        "provider_message_id",
    )

    list_select_related = (
        "campaign",
        "subscriber",
    )

    ordering = (
        "-created_at",
    )

    date_hierarchy = "created_at"

    list_per_page = 50

    # ==================================================
    # READ-ONLY FIELDS
    # ==================================================

    readonly_fields = (
        "campaign",
        "subscriber",
        "email",
        "language",
        "status",
        "attempt_count",
        "provider",
        "provider_message_id",
        "error_message",
        "last_attempt_at",
        "sent_at",
        "created_at",
        "updated_at",
    )

    # ==================================================
    # FORM ORGANIZATION
    # ==================================================

    fieldsets = (
        (
            "Campaign and Recipient",
            {
                "fields": (
                    "campaign",
                    "subscriber",
                    "email",
                    "language",
                ),
            },
        ),
        (
            "Delivery Status",
            {
                "fields": (
                    "status",
                    "attempt_count",
                    "last_attempt_at",
                    "sent_at",
                ),
            },
        ),
        (
            "Email Provider",
            {
                "fields": (
                    "provider",
                    "provider_message_id",
                ),
            },
        ),
        (
            "Error Details",
            {
                "fields": (
                    "error_message",
                ),
            },
        ),
        (
            "Delivery History",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    # ==================================================
    # PERMISSIONS
    # ==================================================

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False