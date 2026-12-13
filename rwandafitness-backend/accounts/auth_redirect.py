
import re

from typing import TypedDict
from urllib.parse import urlencode


# =========================================================
# CONSTANTS
# =========================================================

DEFAULT_LOGIN_REDIRECT = "/coaches"

MAX_REDIRECT_LENGTH = 512

MAX_DRAFT_ID_LENGTH = 36

ALLOWED_CONTEST_PATH = re.compile(
    r"/contests"
    r"(?:/[a-zA-Z0-9_-]+"
    r"(?:/(?:participate|results|winners))?"
    r")?"
)

CONTEST_PARTICIPATION_PATH = re.compile(
    r"/contests/[a-zA-Z0-9_-]+/participate"
)

UUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{12}"
)


# =========================================================
# TYPES
# =========================================================

class AuthRedirectContext(TypedDict):
    next: str | None
    draft: str | None


# =========================================================
# VALIDATE INTERNAL REDIRECT
# =========================================================

def validate_auth_redirect(
    value: str | None,
) -> str | None:

    if not isinstance(value, str):
        return None

    if not value or len(value) > MAX_REDIRECT_LENGTH:
        return None

    if value == "/my-participations":
        return value

    if ALLOWED_CONTEST_PATH.fullmatch(value):
        return value

    return None


# =========================================================
# VALIDATE GUEST DRAFT ID
# =========================================================

def validate_auth_draft(
    value: str | None,
) -> str | None:

    if not isinstance(value, str):
        return None

    if len(value) != MAX_DRAFT_ID_LENGTH:
        return None

    if not UUID_PATTERN.fullmatch(value):
        return None

    return value.lower()


# =========================================================
# VALIDATE AUTHENTICATION CONTEXT
# =========================================================

def validate_auth_context(
    next_path: str | None = None,
    draft_id: str | None = None,
) -> AuthRedirectContext:

    safe_next = validate_auth_redirect(
        next_path,
    )

    safe_draft = None

    # A guest draft is only relevant when returning
    # to a contest participation page.

    if (
        safe_next
        and CONTEST_PARTICIPATION_PATH.fullmatch(
            safe_next,
        )
    ):
        safe_draft = validate_auth_draft(
            draft_id,
        )

    return {
        "next": safe_next,
        "draft": safe_draft,
    }


# =========================================================
# SAFE LOGIN REDIRECT
# =========================================================

def get_safe_login_redirect(
    value: str | None = None,
) -> str:

    return (
        validate_auth_redirect(value)
        or DEFAULT_LOGIN_REDIRECT
    )


# =========================================================
# BUILD AUTHENTICATION QUERY PARAMETERS
# =========================================================

def build_auth_query_params(
    next_path: str | None = None,
    draft_id: str | None = None,
) -> dict[str, str]:

    context = validate_auth_context(
        next_path,
        draft_id,
    )

    params: dict[str, str] = {}

    if context["next"]:
        params["next"] = context["next"]

    if context["draft"]:
        params["draft"] = context["draft"]

    return params


# =========================================================
# APPEND AUTHENTICATION CONTEXT
# =========================================================

def append_auth_context(
    url: str,
    next_path: str | None = None,
    draft_id: str | None = None,
) -> str:

    params = build_auth_query_params(
        next_path,
        draft_id,
    )

    if not params:
        return url

    # Preserve an existing URL fragment.

    base_url, fragment_separator, fragment = (
        url.partition("#")
    )

    if base_url.endswith(("?", "&")):
        separator = ""
    elif "?" in base_url:
        separator = "&"
    else:
        separator = "?"

    result = (
        f"{base_url}"
        f"{separator}"
        f"{urlencode(params)}"
    )

    if fragment_separator:
        result = f"{result}#{fragment}"

    return result


# =========================================================
# BUILD POST-LOGIN REDIRECT
# =========================================================

def build_post_login_redirect(
    next_path: str | None = None,
    draft_id: str | None = None,
) -> str:

    context = validate_auth_context(
        next_path,
        draft_id,
    )

    destination = (
        context["next"]
        or DEFAULT_LOGIN_REDIRECT
    )

    if not context["draft"]:
        return destination

    params = urlencode({
        "draft": context["draft"],
    })

    return f"{destination}?{params}"
