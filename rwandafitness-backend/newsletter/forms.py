
from django import forms
from django.contrib.admin.widgets import FilteredSelectMultiple
from django.contrib.auth import get_user_model
from django.db.models import OuterRef, Subquery
from django.db.models.functions import Lower, Trim

from .models import (
    Subscriber,
    NewsletterCampaign,
)


# ==========================================================
# SEND TEST EMAIL FORM
# ==========================================================

class SendTestEmailForm(forms.Form):

    recipient_email = forms.EmailField(
        label="Recipient email address",
        max_length=254,
        required=True,
        help_text=(
            "The test email will only be sent "
            "to this address."
        ),
        widget=forms.EmailInput(
            attrs={
                "class": "vTextField",
                "placeholder": "example@gmail.com",
                "autocomplete": "email",
                "autofocus": True,
            }
        ),
    )

    def clean_recipient_email(self):
        return (
            self.cleaned_data["recipient_email"]
            .strip()
            .lower()
        )


# ==========================================================
# SUBSCRIBER SELECTION FIELD
# ==========================================================

class SubscriberSelectionField(
    forms.ModelMultipleChoiceField,
):

    def label_from_instance(self, obj):

        full_name = getattr(
            obj,
            "account_full_name",
            "",
        )

        role = getattr(
            obj,
            "account_role",
            "",
        )

        language = obj.get_language_display()

        role_labels = {
            "coach": "Coach",
            "client": "Client",
            "admin": "Admin",
        }

        role_label = role_labels.get(
            role,
            "Subscriber",
        )

        parts = [
            full_name,
            obj.email,
            role_label,
            language,
        ]

        return " | ".join(
            part for part in parts if part
        )


# ==========================================================
# NEWSLETTER CAMPAIGN FORM
# ==========================================================

class NewsletterCampaignForm(forms.ModelForm):

    # ==================================================
    # AUDIENCE
    # ==================================================

    audience = forms.ChoiceField(
        label="Audience",
        choices=NewsletterCampaign.Audience.choices,
        initial=NewsletterCampaign.Audience.ALL_SUBSCRIBERS,
        required=True,
        widget=forms.RadioSelect,
        help_text=(
            "Choose the audience that will receive "
            "this newsletter."
        ),
    )

    # ==================================================
    # CUSTOM RECIPIENTS
    # ==================================================

    selected_subscribers = SubscriberSelectionField(
        label="Custom recipients",
        queryset=Subscriber.objects.none(),
        required=False,
        widget=FilteredSelectMultiple(
            verbose_name="Recipients",
            is_stacked=False,
        ),
        help_text=(
            "Use this field only when Custom selection "
            "is selected. Search by name, email, role "
            "or language, then choose your recipients. "
            "Bilingual campaigns accept both English "
            "and Kinyarwanda subscribers."
        ),
    )

    # ==================================================
    # META
    # ==================================================

    class Meta:
        model = NewsletterCampaign

        fields = [
            "title",
            "subject",
            "preview_text",
            "language",
            "audience",
            "selected_subscribers",
            "content",
            "scheduled_at",
        ]

    # ==================================================
    # INITIALIZATION
    # ==================================================

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Read-only admin forms may exclude this field.
        if "selected_subscribers" not in self.fields:
            return

        User = get_user_model()

        # Match subscriber emails to registered accounts.
        users = (
            User.objects.filter(
                is_active=True,
                email_verified=True,
            )
            .annotate(
                normalized_email=Lower(
                    Trim("email"),
                ),
            )
            .filter(
                normalized_email=OuterRef("email"),
            )
            .order_by("pk")
        )

        # Only active and confirmed subscribers
        # are available for custom selection.
        subscribers = (
            Subscriber.objects.filter(
                is_active=True,
                is_confirmed=True,
            )
            .annotate(
                account_full_name=Subquery(
                    users.values("full_name")[:1],
                ),
                account_role=Subquery(
                    users.values("role")[:1],
                ),
            )
            .order_by(
                "account_full_name",
                "email",
            )
        )

        self.fields[
            "selected_subscribers"
        ].queryset = subscribers

    # ==================================================
    # VALIDATE CAMPAIGN FORM
    # ==================================================

    def clean(self):
        cleaned_data = super().clean()

        # Prevent modifications to prepared campaigns.
        if (
            self.instance.pk
            and not self.instance.is_editable
            and self.has_changed()
        ):
            raise forms.ValidationError(
                "Only draft campaigns can be modified."
            )

        audience = cleaned_data.get("audience")
        language = cleaned_data.get("language")

        selected_subscribers = cleaned_data.get(
            "selected_subscribers",
        )

        # Do not process fields excluded from
        # a read-only admin form.
        if (
            "audience" not in self.fields
            or "selected_subscribers" not in self.fields
        ):
            return cleaned_data

        # Preserve existing field validation errors.
        if (
            "audience" in self.errors
            or "selected_subscribers" in self.errors
            or "language" in self.errors
        ):
            return cleaned_data

        # ----------------------------------------------
        # CUSTOM SELECTION
        # ----------------------------------------------

        if audience == NewsletterCampaign.Audience.CUSTOM:

            if (
                selected_subscribers is None
                or not selected_subscribers.exists()
            ):
                self.add_error(
                    "selected_subscribers",
                    "Select at least one recipient "
                    "for a custom campaign.",
                )

                return cleaned_data

            # Validate recipients against the selected
            # campaign language.
            #
            # English: en
            # Kinyarwanda: rw
            # Bilingual: en and rw
            if language:

                campaign = NewsletterCampaign(
                    language=language,
                )

                invalid_language = (
                    selected_subscribers
                    .exclude(
                        language__in=campaign.accepted_languages,
                    )
                    .exists()
                )

                if invalid_language:
                    self.add_error(
                        "selected_subscribers",
                        "All selected recipients must "
                        "match the campaign language.",
                    )

        # ----------------------------------------------
        # AUTOMATIC AUDIENCES
        # ----------------------------------------------

        else:

            # Ignore custom recipients when an automatic
            # audience is selected.
            cleaned_data["selected_subscribers"] = (
                Subscriber.objects.none()
            )

        return cleaned_data
