
import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.db.models import Exists, OuterRef
from django.db.models.functions import Lower, Trim
from django.utils import timezone

from django_ckeditor_5.fields import CKEditor5Field


# ==========================================================
# SUBSCRIBER
# ==========================================================

class Subscriber(models.Model):

    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        KINYARWANDA = "rw", "Kinyarwanda"

    # ==================================================
    # SUBSCRIBER INFORMATION
    # ==================================================

    email = models.EmailField(
        unique=True,
        max_length=254,
    )

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
        default=Language.ENGLISH,
    )

    # ==================================================
    # SUBSCRIPTION STATUS
    # ==================================================

    is_active = models.BooleanField(
        default=False,
    )

    is_confirmed = models.BooleanField(
        default=False,
    )

    # ==================================================
    # SECURITY TOKENS
    # ==================================================

    confirmation_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    confirmation_sent_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    unsubscribe_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    # ==================================================
    # DATES
    # ==================================================

    subscribed_at = models.DateTimeField(
        auto_now_add=True,
    )

    confirmed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    unsubscribed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ==================================================
    # META
    # ==================================================

    class Meta:
        ordering = ["-subscribed_at"]

        verbose_name = "Subscriber"
        verbose_name_plural = "Subscribers"

        indexes = [
            models.Index(
                fields=["is_active", "is_confirmed", "language"],
                name="newsletter_status_lang_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(is_active=False)
                    | models.Q(is_confirmed=True)
                ),
                name="newsletter_active_requires_confirmed",
            ),
        ]

    def __str__(self):
        return self.email

    # ==================================================
    # PROPERTIES
    # ==================================================

    @property
    def can_receive_newsletter(self):
        return self.is_active and self.is_confirmed

    # ==================================================
    # CONFIRM SUBSCRIPTION
    # ==================================================

    def confirm_subscription(self):
        if self.is_confirmed:
            return

        self.is_confirmed = True
        self.is_active = True
        self.confirmed_at = timezone.now()
        self.unsubscribed_at = None

        self.confirmation_token = uuid.uuid4()

        self.save(
            update_fields=[
                "is_confirmed",
                "is_active",
                "confirmed_at",
                "unsubscribed_at",
                "confirmation_token",
                "updated_at",
            ]
        )

    # ==================================================
    # UNSUBSCRIBE
    # ==================================================

    def unsubscribe(self):
        if (
            not self.is_active
            and self.unsubscribed_at
            and self.confirmation_sent_at is None
        ):
            return

        self.is_active = False
        self.unsubscribed_at = timezone.now()

        self.confirmation_token = uuid.uuid4()
        self.confirmation_sent_at = None

        self.save(
            update_fields=[
                "is_active",
                "unsubscribed_at",
                "confirmation_token",
                "confirmation_sent_at",
                "updated_at",
            ]
        )

    # ==================================================
    # RESUBSCRIBE
    # ==================================================

    def resubscribe(self):
        if self.is_active:
            return

        self.is_active = False
        self.is_confirmed = False
        self.confirmed_at = None
        self.confirmation_sent_at = None
        self.confirmation_token = uuid.uuid4()

        self.save(
            update_fields=[
                "is_active",
                "is_confirmed",
                "confirmed_at",
                "confirmation_sent_at",
                "confirmation_token",
                "updated_at",
            ]
        )

    # ==================================================
    # SAVE
    # ==================================================

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()

        super().save(*args, **kwargs)


# ==========================================================
# NEWSLETTER CAMPAIGN
# ==========================================================

class NewsletterCampaign(models.Model):

    # ==================================================
    # LANGUAGE
    # ==================================================

    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        KINYARWANDA = "rw", "Kinyarwanda"
        BILINGUAL = "bi", "Bilingual (English & Kinyarwanda)"

    # ==================================================
    # STATUS
    # ==================================================

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        READY = "ready", "Ready"
        QUEUED = "queued", "Queued"
        SENDING = "sending", "Sending"
        SENT = "sent", "Sent"
        PARTIAL = "partial", "Partially sent"
        FAILED = "failed", "Failed"
        CANCELED = "canceled", "Canceled"

    # ==================================================
    # AUDIENCE
    # ==================================================

    class Audience(models.TextChoices):
        ALL_SUBSCRIBERS = (
            "all_subscribers",
            "All subscribers",
        )

        ALL_COACHES = (
            "all_coaches",
            "All coaches",
        )

        ALL_CLIENTS = (
            "all_clients",
            "All clients",
        )

        COACHES_AND_CLIENTS = (
            "coaches_and_clients",
            "All coaches and clients",
        )

        CUSTOM = (
            "custom",
            "Custom selection",
        )

    # ==================================================
    # CAMPAIGN INFORMATION
    # ==================================================

    title = models.CharField(
        max_length=255,
        help_text="Internal campaign name.",
    )

    subject = models.CharField(
        max_length=255,
        help_text="Email subject displayed to subscribers.",
    )

    preview_text = models.CharField(
        max_length=255,
        blank=True,
        help_text="Short preview displayed in the email inbox.",
    )

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
        default=Language.ENGLISH,
        db_index=True,
        help_text=(
            "Select English, Kinyarwanda, or a bilingual "
            "campaign containing both languages."
        ),
    )

    # ==================================================
    # AUDIENCE SELECTION
    # ==================================================

    audience = models.CharField(
        max_length=30,
        choices=Audience.choices,
        default=Audience.ALL_SUBSCRIBERS,
        db_index=True,
        help_text="Select the target audience for this campaign.",
    )

    selected_subscribers = models.ManyToManyField(
        Subscriber,
        blank=True,
        related_name="custom_campaigns",
        help_text=(
            "Select individual subscribers when using "
            "Custom selection."
        ),
    )

    # ==================================================
    # CONTENT
    # ==================================================

    content = CKEditor5Field(
        config_name="default",
        help_text=(
            "Main newsletter content. For bilingual campaigns, "
            "include both English and Kinyarwanda versions."
        ),
    )

    # ==================================================
    # STATUS
    # ==================================================

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
    )

    # ==================================================
    # SENDING AUTHORIZATION
    # ==================================================

    authorized_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
        help_text=(
            "Date and time when sending was explicitly "
            "authorized."
        ),
    )

    authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="authorized_newsletter_campaigns",
        help_text="User who authorized the campaign sending.",
    )

    queued_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
        help_text=(
            "Date and time when the campaign was placed "
            "in the sending queue."
        ),
    )

    # ==================================================
    # SCHEDULING
    # ==================================================

    scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional scheduled sending date.",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    # ==================================================
    # TEST EMAIL
    # ==================================================

    test_sent_at = models.DateTimeField(
        null=True,
        blank=True,
        editable=False,
    )

    test_sent_to = models.EmailField(
        max_length=254,
        blank=True,
        editable=False,
    )

    # ==================================================
    # DATES
    # ==================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ==================================================
    # META
    # ==================================================

    class Meta:
        ordering = ["-created_at"]

        verbose_name = "Newsletter Campaign"
        verbose_name_plural = "Newsletter Campaigns"

        indexes = [
            models.Index(
                fields=["status", "scheduled_at"],
                name="newsletter_campaign_sched_idx",
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_language_display()})"

    # ==================================================
    # CAMPAIGN PROPERTIES
    # ==================================================

    @property
    def is_editable(self):
        return self.status == self.Status.DRAFT

    @property
    def is_finished(self):
        return self.status in [
            self.Status.SENT,
            self.Status.PARTIAL,
            self.Status.FAILED,
            self.Status.CANCELED,
        ]

    # ==================================================
    # AUTHORIZATION PROPERTIES
    # ==================================================

    @property
    def is_authorized(self):
        return self.authorized_at is not None

    @property
    def can_authorize_sending(self):
        return (
            self.pk is not None
            and self.status == self.Status.READY
            and not self.is_authorized
            and self.pending_count > 0
        )

    @property
    def is_due_for_sending(self):
        if not self.is_authorized:
            return False

        if self.status not in [
            self.Status.QUEUED,
            self.Status.SENDING,
        ]:
            return False

        return (
            self.scheduled_at is None
            or self.scheduled_at <= timezone.now()
        )

    # ==================================================
    # LANGUAGE PROPERTIES
    # ==================================================

    @property
    def is_bilingual(self):
        return self.language == self.Language.BILINGUAL

    @property
    def accepted_languages(self):
        if self.is_bilingual:
            return (
                Subscriber.Language.ENGLISH,
                Subscriber.Language.KINYARWANDA,
            )

        if self.language in Subscriber.Language.values:
            return (self.language,)

        return ()

    # ==================================================
    # DELIVERY STATISTICS
    # ==================================================

    @property
    def total_recipients(self):
        return self.deliveries.count()

    @property
    def sent_count(self):
        return self.deliveries.filter(
            status=NewsletterDelivery.Status.SENT,
        ).count()

    @property
    def failed_count(self):
        return self.deliveries.filter(
            status=NewsletterDelivery.Status.FAILED,
        ).count()

    @property
    def pending_count(self):
        return self.deliveries.filter(
            status=NewsletterDelivery.Status.PENDING,
        ).count()

    @property
    def skipped_count(self):
        return self.deliveries.filter(
            status=NewsletterDelivery.Status.SKIPPED,
        ).count()

    @property
    def uncertain_count(self):
        return self.deliveries.filter(
            status=NewsletterDelivery.Status.UNCERTAIN,
        ).count()

    @property
    def success_rate(self):
        total = self.sent_count + self.failed_count

        if total == 0:
            return 0.0

        return round(
            (self.sent_count / total) * 100,
            2,
        )

    # ==================================================
    # LANGUAGE COMPATIBILITY
    # ==================================================

    def accepts_language(self, language):
        return language in self.accepted_languages

    # ==================================================
    # ELIGIBLE SUBSCRIBERS
    # ==================================================

    def get_eligible_subscribers(self):

        subscribers = Subscriber.objects.filter(
            is_active=True,
            is_confirmed=True,
            language__in=self.accepted_languages,
        )

        # ----------------------------------------------
        # ALL SUBSCRIBERS
        # ----------------------------------------------

        if self.audience == self.Audience.ALL_SUBSCRIBERS:
            return subscribers

        # ----------------------------------------------
        # CUSTOM SELECTION
        # ----------------------------------------------

        if self.audience == self.Audience.CUSTOM:

            if not self.pk:
                return subscribers.none()

            return subscribers.filter(
                custom_campaigns=self,
            ).distinct()

        # ----------------------------------------------
        # REGISTERED USERS
        # ----------------------------------------------

        User = get_user_model()

        users = User.objects.filter(
            is_active=True,
            email_verified=True,
        ).annotate(
            normalized_email=Lower(Trim("email")),
        ).filter(
            normalized_email=OuterRef("email"),
        )

        # ----------------------------------------------
        # ALL COACHES
        # ----------------------------------------------

        if self.audience == self.Audience.ALL_COACHES:

            users = users.filter(
                role="coach",
            )

        # ----------------------------------------------
        # ALL CLIENTS
        # ----------------------------------------------

        elif self.audience == self.Audience.ALL_CLIENTS:

            users = users.filter(
                role="client",
            )

        # ----------------------------------------------
        # ALL COACHES AND CLIENTS
        # ----------------------------------------------

        elif self.audience == self.Audience.COACHES_AND_CLIENTS:

            users = users.filter(
                role__in=["coach", "client"],
            )

        else:
            return subscribers.none()

        return subscribers.filter(
            Exists(users),
        )


# ==========================================================
# NEWSLETTER DELIVERY
# ==========================================================

class NewsletterDelivery(models.Model):

    # ==================================================
    # STATUS
    # ==================================================

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENDING = "sending", "Sending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"
        UNCERTAIN = "uncertain", "Uncertain"

    # ==================================================
    # RELATIONSHIPS
    # ==================================================

    campaign = models.ForeignKey(
        NewsletterCampaign,
        on_delete=models.CASCADE,
        related_name="deliveries",
    )

    subscriber = models.ForeignKey(
        Subscriber,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="newsletter_deliveries",
    )

    # ==================================================
    # RECIPIENT SNAPSHOT
    # ==================================================

    email = models.EmailField(
        max_length=254,
    )

    language = models.CharField(
        max_length=2,
        choices=Subscriber.Language.choices,
        default=Subscriber.Language.ENGLISH,
    )

    # ==================================================
    # DELIVERY STATUS
    # ==================================================

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    attempt_count = models.PositiveIntegerField(
        default=0,
    )

    # ==================================================
    # PROVIDER INFORMATION
    # ==================================================

    provider = models.CharField(
        max_length=50,
        default="brevo",
    )

    provider_message_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
    )

    error_message = models.TextField(
        blank=True,
    )

    # ==================================================
    # DATES
    # ==================================================

    last_attempt_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    # ==================================================
    # META
    # ==================================================

    class Meta:
        ordering = ["-created_at"]

        verbose_name = "Newsletter Delivery"
        verbose_name_plural = "Newsletter Deliveries"

        indexes = [
            models.Index(
                fields=["campaign", "status"],
                name="newsletter_delivery_status_idx",
            ),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["campaign", "email"],
                name="newsletter_unique_campaign_email",
            ),
        ]

    def __str__(self):
        return (
            f"{self.campaign.title} - "
            f"{self.email} - "
            f"{self.get_status_display()}"
        )

    # ==================================================
    # PROPERTIES
    # ==================================================

    @property
    def can_send(self):
        if self.status != self.Status.PENDING:
            return False

        if not self.subscriber:
            return False

        return (
            self.subscriber.can_receive_newsletter
            and self.campaign.accepts_language(
                self.subscriber.language,
            )
            and self.campaign.accepts_language(
                self.language,
            )
            and self.subscriber.language == self.language
            and self.subscriber.email == self.email
        )

    # ==================================================
    # SAVE
    # ==================================================

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()

        super().save(*args, **kwargs)
