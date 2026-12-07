
from __future__ import annotations

import logging
from urllib.parse import urljoin, urlsplit

import bleach

from bs4 import BeautifulSoup

from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import (
    Subscriber,
    NewsletterCampaign,
    NewsletterDelivery,
)

from .services import (
    NewsletterError,
    NewsletterEmailError,
    get_frontend_url,
    build_unsubscribe_url,
)


logger = logging.getLogger(__name__)


# ==========================================================
# EXCEPTIONS
# ==========================================================

class CampaignError(NewsletterError):
    pass


class CampaignConfigurationError(CampaignError):
    pass


class CampaignValidationError(CampaignError):
    pass


class CampaignStatusError(CampaignError):
    pass


# ==========================================================
# ALLOWED HTML
# ==========================================================

ALLOWED_TAGS = [
    "p",
    "br",
    "h1",
    "h2",
    "h3",
    "h4",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "ul",
    "ol",
    "li",
    "blockquote",
    "a",
    "img",
    "figure",
    "figcaption",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "th",
    "td",
    "hr",
    "div",
    "span",
]

ALLOWED_ATTRIBUTES = {
    "a": [
        "href",
        "title",
    ],
    "img": [
        "src",
        "alt",
        "width",
        "height",
        "title",
    ],
    "td": [
        "colspan",
        "rowspan",
    ],
    "th": [
        "colspan",
        "rowspan",
    ],
}

ALLOWED_PROTOCOLS = [
    "http",
    "https",
    "mailto",
]


# ==========================================================
# CONFIGURATION
# ==========================================================

def get_newsletter_configuration():
    frontend_url = get_frontend_url()

    logo_url = getattr(
        settings,
        "NEWSLETTER_LOGO_URL",
        f"{frontend_url}/logo-rwandafitness-v8.png",
    )

    contact_email = getattr(
        settings,
        "NEWSLETTER_CONTACT_EMAIL",
        "",
    ).strip()

    company_address = getattr(
        settings,
        "NEWSLETTER_COMPANY_ADDRESS",
        "",
    ).strip()

    media_base_url = (
        getattr(
            settings,
            "NEWSLETTER_MEDIA_BASE_URL",
            "",
        ).strip()
        or frontend_url
    ).rstrip("/")

    from_email = getattr(
        settings,
        "NEWSLETTER_FROM_EMAIL",
        settings.DEFAULT_FROM_EMAIL,
    )

    return {
        "frontend_url": frontend_url,
        "logo_url": logo_url,
        "contact_email": contact_email,
        "company_address": company_address,
        "media_base_url": media_base_url,
        "from_email": from_email,
    }


# ==========================================================
# VALIDATE PUBLIC URL
# ==========================================================

def is_public_https_url(value: str):
    try:
        parsed = urlsplit(value)

        if parsed.scheme != "https":
            return False

        if not parsed.hostname:
            return False

        if parsed.username or parsed.password:
            return False

        if parsed.hostname in {
            "localhost",
            "127.0.0.1",
            "0.0.0.0",
            "::1",
        }:
            return False

        return True

    except ValueError:
        return False


# ==========================================================
# VALIDATE CONFIGURATION
# ==========================================================

def validate_newsletter_configuration(
    configuration: dict,
    *,
    is_test: bool = False,
):
    if not configuration["from_email"]:
        raise CampaignConfigurationError(
            "Newsletter sender email is missing."
        )

    if is_test:
        return

    contact_email = configuration["contact_email"]

    if not contact_email:
        raise CampaignConfigurationError(
            "Newsletter contact email is missing."
        )

    try:
        validate_email(contact_email)

    except ValidationError as exc:
        raise CampaignConfigurationError(
            "Newsletter contact email is invalid."
        ) from exc

    if not configuration["company_address"]:
        raise CampaignConfigurationError(
            "Company mailing address is missing."
        )

    for key in (
        "frontend_url",
        "logo_url",
        "media_base_url",
    ):
        if not is_public_https_url(
            configuration[key]
        ):
            raise CampaignConfigurationError(
                f"Invalid production HTTPS URL: {key}."
            )


# ==========================================================
# WEBSITE URL
# ==========================================================

def build_website_url(language: str):
    # Bilingual is a campaign language, not a
    # supported frontend locale.
    if language == NewsletterCampaign.Language.BILINGUAL:
        language = Subscriber.Language.ENGLISH

    if language not in Subscriber.Language.values:
        raise CampaignValidationError(
            "Invalid website language."
        )

    return (
        f"{get_frontend_url()}/"
        f"{language}"
    )


# ==========================================================
# CLEAN HTML CONTENT
# ==========================================================

def sanitize_campaign_html(
    content: str,
    language: str,
):
    configuration = get_newsletter_configuration()

    soup = BeautifulSoup(
        content or "",
        "html.parser",
    )

    # Remove unwanted elements and their content.
    for element in soup.find_all(
        [
            "script",
            "style",
            "iframe",
            "object",
            "embed",
            "form",
            "input",
            "button",
        ]
    ):
        element.decompose()

    # Convert image URLs to absolute URLs.
    for image in soup.find_all("img"):
        source = image.get("src", "").strip()

        if not source:
            image.decompose()
            continue

        absolute_url = urljoin(
            configuration["media_base_url"] + "/",
            source,
        )

        if urlsplit(absolute_url).scheme not in {
            "http",
            "https",
        }:
            image.decompose()
            continue

        image["src"] = absolute_url

        if not image.get("alt"):
            image["alt"] = "RwandaFitness"

    # Convert relative links to absolute URLs.
    #
    # Bilingual campaigns use English as the default
    # locale for relative links without a locale.
    #
    # Explicit /en/ and /rw/ links remain unchanged
    # apart from being converted to absolute URLs.
    for link in soup.find_all("a"):
        href = link.get("href", "").strip()

        if not href:
            link.attrs.pop("href", None)
            continue

        absolute_url = urljoin(
            build_website_url(language) + "/",
            href,
        )

        if urlsplit(absolute_url).scheme not in {
            "http",
            "https",
            "mailto",
        }:
            link.attrs.pop("href", None)
            continue

        link["href"] = absolute_url

    cleaned_html = bleach.clean(
        str(soup),
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
        strip_comments=True,
    )

    return cleaned_html


# ==========================================================
# CONVERT HTML TO PLAIN TEXT
# ==========================================================

def html_to_plain_text(content_html: str):
    soup = BeautifulSoup(
        content_html or "",
        "html.parser",
    )

    # Preserve useful link destinations.
    for link in soup.find_all("a"):
        href = link.get("href", "")

        label = link.get_text(
            " ",
            strip=True,
        )

        if href and href != label:
            link.replace_with(
                f"{label} ({href})"
                if label
                else href
            )

    # Preserve image descriptions.
    for image in soup.find_all("img"):
        alt = image.get("alt", "")

        image.replace_with(
            f"[{alt}]" if alt else ""
        )

    for line_break in soup.find_all("br"):
        line_break.replace_with("\n")

    for element in soup.find_all(
        [
            "p",
            "h1",
            "h2",
            "h3",
            "h4",
            "blockquote",
            "div",
            "figure",
            "tr",
        ]
    ):
        element.append("\n\n")

    for item in soup.find_all("li"):
        item.insert(0, "- ")
        item.append("\n")

    text = soup.get_text()

    lines = [
        line.strip()
        for line in text.splitlines()
    ]

    result = []

    for line in lines:
        if line:
            result.append(line)

        elif result and result[-1] != "":
            result.append("")

    return "\n".join(result).strip()


# ==========================================================
# VALIDATE CAMPAIGN
# ==========================================================

def validate_campaign(
    campaign: NewsletterCampaign,
):
    if not campaign.pk:
        raise CampaignValidationError(
            "Save the campaign before sending."
        )

    if not campaign.title.strip():
        raise CampaignValidationError(
            "Campaign title is required."
        )

    subject = campaign.subject.strip()

    if not subject:
        raise CampaignValidationError(
            "Email subject is required."
        )

    if "\n" in subject or "\r" in subject:
        raise CampaignValidationError(
            "Email subject contains invalid characters."
        )

    # Validate campaign language.
    #
    # Supported campaign languages:
    # - English
    # - Kinyarwanda
    # - Bilingual
    if campaign.language not in NewsletterCampaign.Language.values:
        raise CampaignValidationError(
            "Invalid campaign language."
        )

    # Validate campaign audience.
    if campaign.audience not in NewsletterCampaign.Audience.values:
        raise CampaignValidationError(
            "Invalid campaign audience."
        )

    content_html = sanitize_campaign_html(
        campaign.content,
        campaign.language,
    )

    content_text = html_to_plain_text(
        content_html,
    )

    if not content_text:
        raise CampaignValidationError(
            "Newsletter content is empty."
        )

    return content_html, content_text


# ==========================================================
# BUILD EMAIL CONTEXT
# ==========================================================

def build_campaign_context(
    campaign: NewsletterCampaign,
    subscriber: Subscriber | None = None,
    *,
    is_test: bool = False,
):
    configuration = get_newsletter_configuration()

    validate_newsletter_configuration(
        configuration,
        is_test=is_test,
    )

    content_html, content_text = validate_campaign(
        campaign,
    )

    unsubscribe_url = ""

    # Determine the default website language.
    #
    # A bilingual test email uses English as the
    # default website locale.
    if campaign.is_bilingual:
        recipient_language = Subscriber.Language.ENGLISH

    else:
        recipient_language = campaign.language

    if not is_test:

        # A real campaign requires a subscriber.
        if subscriber is None:
            raise CampaignValidationError(
                "A subscriber is required."
            )

        # Check subscription consent.
        if not subscriber.can_receive_newsletter:
            raise CampaignValidationError(
                "Subscriber is not eligible."
            )

        # Check subscriber language compatibility.
        #
        # English campaigns accept en.
        # Kinyarwanda campaigns accept rw.
        # Bilingual campaigns accept en and rw.
        if not campaign.accepts_language(
            subscriber.language,
        ):
            raise CampaignValidationError(
                "Subscriber language does not match."
            )

        # Check the current campaign audience.
        if not campaign.get_eligible_subscribers().filter(
            pk=subscriber.pk,
            email=subscriber.email,
        ).exists():
            raise CampaignValidationError(
                "Subscriber does not match "
                "the campaign audience."
            )

        # Preserve the individual subscriber language.
        recipient_language = subscriber.language

        # Build the individual unsubscribe URL.
        unsubscribe_url = build_unsubscribe_url(
            subscriber,
        )

        if not is_public_https_url(unsubscribe_url):
            raise CampaignConfigurationError(
                "Invalid unsubscribe URL."
            )

    return {
        "subject": campaign.subject,
        "preview_text": campaign.preview_text,

        # Campaign language and bilingual status.
        "language": campaign.language,
        "is_bilingual": campaign.is_bilingual,

        # Individual recipient language.
        "recipient_language": recipient_language,

        # Newsletter content.
        "content_html": content_html,
        "content_text": content_text,

        # Website links.
        "website_url": build_website_url(
            recipient_language,
        ),
        "website_url_en": build_website_url(
            Subscriber.Language.ENGLISH,
        ),
        "website_url_rw": build_website_url(
            Subscriber.Language.KINYARWANDA,
        ),

        # Branding and subscription information.
        "logo_url": configuration["logo_url"],
        "unsubscribe_url": unsubscribe_url,
        "contact_email": configuration["contact_email"],
        "company_address": configuration["company_address"],
        "current_year": timezone.now().year,
        "is_test": is_test,
    }


# ==========================================================
# RENDER EMAIL
# ==========================================================

def render_campaign_email(
    campaign: NewsletterCampaign,
    subscriber: Subscriber | None = None,
    *,
    is_test: bool = False,
):
    context = build_campaign_context(
        campaign,
        subscriber,
        is_test=is_test,
    )

    html_content = render_to_string(
        "newsletter/campaign.html",
        context,
    )

    text_content = render_to_string(
        "newsletter/campaign.txt",
        context,
    ).strip()

    return {
        "html": html_content,
        "text": text_content,
        "context": context,
    }


# ==========================================================
# BUILD EMAIL MESSAGE
# ==========================================================

def build_campaign_message(
    campaign: NewsletterCampaign,
    recipient_email: str,
    subscriber: Subscriber | None = None,
    *,
    is_test: bool = False,
):
    recipient_email = (
        recipient_email.strip().lower()
    )

    try:
        validate_email(recipient_email)

    except ValidationError as exc:
        raise CampaignValidationError(
            "Invalid recipient email address."
        ) from exc

    if not is_test:
        if subscriber is None:
            raise CampaignValidationError(
                "Subscriber is required."
            )

        if recipient_email != subscriber.email:
            raise CampaignValidationError(
                "Recipient email does not match subscriber."
            )

    configuration = get_newsletter_configuration()

    rendered = render_campaign_email(
        campaign,
        subscriber,
        is_test=is_test,
    )

    subject = campaign.subject.strip()

    if is_test:
        subject = f"[TEST] {subject}"

    headers = {}

    unsubscribe_url = rendered["context"][
        "unsubscribe_url"
    ]

    if unsubscribe_url and not is_test:
        headers["List-Unsubscribe"] = (
            f"<{unsubscribe_url}>"
        )

    reply_to = []

    if configuration["contact_email"]:
        reply_to.append(
            configuration["contact_email"]
        )

    message = EmailMultiAlternatives(
        subject=subject,
        body=rendered["text"],
        from_email=configuration["from_email"],
        to=[recipient_email],
        reply_to=reply_to,
        headers=headers,
    )

    message.attach_alternative(
        rendered["html"],
        "text/html",
    )

    return message


# ==========================================================
# SEND TEST EMAIL
# ==========================================================

def send_test_email(
    campaign: NewsletterCampaign,
    recipient_email: str,
):
    if not campaign.pk:
        raise CampaignValidationError(
            "Save the campaign before sending a test."
        )

    # Reload the current campaign from the database.
    campaign.refresh_from_db()

    if campaign.status != NewsletterCampaign.Status.DRAFT:
        raise CampaignStatusError(
            "Only draft campaigns can send test emails."
        )

    recipient_email = (
        recipient_email.strip().lower()
    )

    # Preserve the campaign revision being tested.
    campaign_revision = campaign.updated_at

    message = build_campaign_message(
        campaign=campaign,
        recipient_email=recipient_email,
        is_test=True,
    )

    try:
        sent_count = message.send(
            fail_silently=False,
        )

        if sent_count != 1:
            raise NewsletterEmailError(
                "Test email could not be sent."
            )

    except Exception as exc:
        logger.error(
            "Newsletter test email failed "
            "for campaign_id=%s",
            campaign.pk,
        )

        raise NewsletterEmailError(
            "Unable to send newsletter test email."
        ) from exc

    now = timezone.now()

    # Record the test only if the campaign has not
    # changed while the email was being sent.
    updated_count = NewsletterCampaign.objects.filter(
        pk=campaign.pk,
        status=NewsletterCampaign.Status.DRAFT,
        updated_at=campaign_revision,
    ).update(
        test_sent_at=now,
        test_sent_to=recipient_email,
        updated_at=now,
    )

    if updated_count != 1:
        raise CampaignStatusError(
            "The test email was sent, but the campaign "
            "changed during the operation. Reload the "
            "campaign before sending another test."
        )

    campaign.refresh_from_db()

    logger.info(
        "Newsletter test email sent "
        "for campaign_id=%s",
        campaign.pk,
    )

    return campaign


# ==========================================================
# PREPARE CAMPAIGN
# ==========================================================

@transaction.atomic
def prepare_campaign(
    campaign: NewsletterCampaign,
):
    if not campaign.pk:
        raise CampaignValidationError(
            "Save the campaign before preparing it."
        )

    # Lock the campaign to prevent concurrent preparation.
    try:
        campaign = (
            NewsletterCampaign.objects
            .select_for_update()
            .get(pk=campaign.pk)
        )

    except NewsletterCampaign.DoesNotExist as exc:
        raise CampaignValidationError(
            "Campaign does not exist."
        ) from exc

    # Prevent duplicate preparation.
    if campaign.status == NewsletterCampaign.Status.READY:
        return campaign

    # Only draft campaigns can be prepared.
    if campaign.status != NewsletterCampaign.Status.DRAFT:
        raise CampaignStatusError(
            "Only draft campaigns can be prepared."
        )

    # Validate campaign content, language and audience.
    validate_campaign(campaign)

    # Require a successful test email.
    if not campaign.test_sent_at:
        raise CampaignValidationError(
            "Send a test email before preparing "
            "the campaign."
        )

    # Require a new test after campaign modifications.
    if campaign.updated_at > campaign.test_sent_at:
        raise CampaignValidationError(
            "The campaign has been modified since "
            "the last test email. Send a new test email."
        )

    # Prevent inconsistent campaign history.
    if campaign.deliveries.exists():
        raise CampaignStatusError(
            "This draft campaign already has "
            "delivery records."
        )

    # Validate custom recipient selection.
    if campaign.audience == NewsletterCampaign.Audience.CUSTOM:

        if not campaign.selected_subscribers.exists():
            raise CampaignValidationError(
                "Select at least one subscriber "
                "for a custom campaign."
            )

    # Select eligible subscribers according to:
    #
    # - Selected campaign audience
    # - Accepted campaign languages
    # - Active and confirmed subscription
    # - Account status and verified email
    # - User role when applicable
    # - Custom subscriber selection
    #
    # Bilingual campaigns accept both en and rw.
    # Audience filtering is centralized in the model.
    subscribers = (
        campaign.get_eligible_subscribers()
        .order_by("pk")
    )

    recipient_count = 0

    batch = []

    # Create delivery records in batches.
    for subscriber in subscribers.iterator(
        chunk_size=500,
    ):
        batch.append(
            NewsletterDelivery(
                campaign=campaign,
                subscriber=subscriber,
                email=subscriber.email.strip().lower(),

                # Preserve the individual subscriber
                # language, including for bilingual
                # campaigns.
                language=subscriber.language,

                status=NewsletterDelivery.Status.PENDING,
                provider="brevo",
            )
        )

        recipient_count += 1

        if len(batch) >= 500:
            NewsletterDelivery.objects.bulk_create(
                batch,
                batch_size=500,
            )

            batch.clear()

    # Create remaining delivery records.
    if batch:
        NewsletterDelivery.objects.bulk_create(
            batch,
            batch_size=500,
        )

    # Do not prepare a campaign without eligible recipients.
    if recipient_count == 0:
        raise CampaignValidationError(
            "No eligible subscribers match the selected "
            f"audience ({campaign.get_audience_display()}) "
            f"and language ({campaign.get_language_display()})."
        )

    # Mark the campaign as ready.
    campaign.status = NewsletterCampaign.Status.READY

    campaign.save(
        update_fields=[
            "status",
            "updated_at",
        ]
    )

    logger.info(
        "Newsletter campaign prepared "
        "campaign_id=%s audience=%s language=%s recipients=%s",
        campaign.pk,
        campaign.audience,
        campaign.language,
        recipient_count,
    )

    return campaign



# ==========================================================
# AUTHORIZE CAMPAIGN SENDING
# ==========================================================

@transaction.atomic
def authorize_campaign(
    campaign: NewsletterCampaign,
    *,
    authorized_by,
    scheduled_at: datetime | None = None,
):
    if not campaign.pk:
        raise CampaignValidationError(
            "Save the campaign before authorizing sending."
        )

    # Require an authenticated and authorized administrator.
    if (
        authorized_by is None
        or not authorized_by.is_authenticated
        or not authorized_by.is_active
        or not authorized_by.is_staff
        or not authorized_by.pk
    ):
        raise CampaignValidationError(
            "An active administrator is required "
            "to authorize campaign sending."
        )

    if not authorized_by.has_perm(
        "newsletter.change_newslettercampaign"
    ):
        raise CampaignValidationError(
            "You do not have permission to authorize "
            "newsletter campaigns."
        )

    # Lock the campaign to prevent concurrent authorization.
    try:
        campaign = (
            NewsletterCampaign.objects
            .select_for_update()
            .get(pk=campaign.pk)
        )

    except NewsletterCampaign.DoesNotExist as exc:
        raise CampaignValidationError(
            "Campaign does not exist."
        ) from exc

    # Prevent duplicate authorization.
    if campaign.is_authorized:
        raise CampaignStatusError(
            "This campaign has already been authorized."
        )

    # Only prepared campaigns can be authorized.
    if campaign.status != NewsletterCampaign.Status.READY:
        raise CampaignStatusError(
            "Only ready campaigns can be authorized."
        )

    # Validate campaign content, language and audience.
    validate_campaign(campaign)

    # Validate newsletter configuration.
    configuration = get_newsletter_configuration()

    validate_newsletter_configuration(
        configuration,
        is_test=False,
    )

    # Require a successful test email.
    if not campaign.test_sent_at:
        raise CampaignValidationError(
            "A successful test email is required "
            "before authorizing sending."
        )

    # Require prepared delivery records.
    if not campaign.deliveries.exists():
        raise CampaignValidationError(
            "This campaign has no prepared recipients."
        )

    # Prevent authorization when delivery processing
    # has already started.
    if campaign.deliveries.exclude(
        status=NewsletterDelivery.Status.PENDING,
    ).exists():
        raise CampaignStatusError(
            "This campaign contains delivery records "
            "that have already been processed."
        )

    # Validate scheduling.
    now = timezone.now()

    if scheduled_at is not None:

        if not isinstance(scheduled_at, datetime):
            raise CampaignValidationError(
                "Invalid scheduled sending date."
            )

        if timezone.is_naive(scheduled_at):
            raise CampaignValidationError(
                "The scheduled sending date must "
                "include timezone information."
            )

        if scheduled_at <= now:
            raise CampaignValidationError(
                "The scheduled sending date must "
                "be in the future."
            )

    # Record explicit authorization.
    campaign.authorized_at = now
    campaign.authorized_by = authorized_by

    # None means immediate sending.
    campaign.scheduled_at = scheduled_at

    # Queue insertion will be handled separately.
    campaign.queued_at = None

    campaign.status = NewsletterCampaign.Status.QUEUED

    campaign.save(
        update_fields=[
            "authorized_at",
            "authorized_by",
            "scheduled_at",
            "queued_at",
            "status",
            "updated_at",
        ]
    )

    logger.info(
        "Newsletter campaign authorized "
        "campaign_id=%s authorized_by=%s scheduled_at=%s",
        campaign.pk,
        authorized_by.pk,
        scheduled_at,
    )

    return campaign
