
export const DEFAULT_LOGIN_REDIRECT = "/coaches";

const MAX_REDIRECT_LENGTH = 512;

const ALLOWED_CONTEST_PATH =
  /^\/contests(?:\/[a-zA-Z0-9_-]+(?:\/(?:participate|results|winners))?)?$/;

const CONTEST_PARTICIPATION_PATH =
  /^\/contests\/[a-zA-Z0-9_-]+\/participate$/;

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// =========================================================
// TYPES
// =========================================================

export type AuthRoute =
  | "/login"
  | "/register"
  | "/check-email"
  | "/email-verified"
  | "/forgot-password"
  | "/reset-password";

export interface AuthRedirectContext {
  next: string | null;
  draft: string | null;
}

// =========================================================
// VALIDATE REDIRECT
// =========================================================

export function validateAuthRedirect(
  value: string | null | undefined,
): string | null {
  if (
    !value ||
    value.length > MAX_REDIRECT_LENGTH
  ) {
    return null;
  }

  if (value === "/my-participations") {
    return value;
  }

  if (ALLOWED_CONTEST_PATH.test(value)) {
    return value;
  }

  return null;
}

// =========================================================
// VALIDATE GUEST DRAFT ID
// =========================================================

export function validateAuthDraft(
  value: string | null | undefined,
): string | null {
  if (
    !value ||
    !UUID_PATTERN.test(value)
  ) {
    return null;
  }

  return value.toLowerCase();
}

// =========================================================
// VALIDATE AUTHENTICATION CONTEXT
// =========================================================

export function validateAuthContext(
  next: string | null | undefined,
  draft: string | null | undefined,
): AuthRedirectContext {
  const safeNext =
    validateAuthRedirect(next);

  // A guest draft is only relevant when returning
  // to a contest participation page.

  const safeDraft =
    safeNext &&
    CONTEST_PARTICIPATION_PATH.test(safeNext)
      ? validateAuthDraft(draft)
      : null;

  return {
    next: safeNext,
    draft: safeDraft,
  };
}

// =========================================================
// READ AUTHENTICATION CONTEXT
// =========================================================

export function getAuthContext(): AuthRedirectContext {
  if (typeof window === "undefined") {
    return {
      next: null,
      draft: null,
    };
  }

  const params = new URLSearchParams(
    window.location.search,
  );

  return validateAuthContext(
    params.get("next"),
    params.get("draft"),
  );
}

// =========================================================
// READ REDIRECT
// =========================================================

export function getAuthRedirect(): string | null {
  return getAuthContext().next;
}

// =========================================================
// READ DRAFT ID
// =========================================================

export function getAuthDraft(): string | null {
  return getAuthContext().draft;
}

// =========================================================
// BUILD POST-LOGIN DESTINATION
// =========================================================

export function buildPostLoginRedirect(
  next: string | null | undefined,
  draft?: string | null,
): string {
  const context =
    validateAuthContext(next, draft);

  const destination =
    context.next ?? DEFAULT_LOGIN_REDIRECT;

  if (!context.draft) {
    return destination;
  }

  const params = new URLSearchParams({
    draft: context.draft,
  });

  return `${destination}?${params.toString()}`;
}

// =========================================================
// SAFE LOGIN REDIRECT
// =========================================================

export function getSafeLoginRedirect(): string {
  const context = getAuthContext();

  return buildPostLoginRedirect(
    context.next,
    context.draft,
  );
}

// =========================================================
// BUILD AUTHENTICATION URL
// =========================================================

export function buildAuthHref(
  route: AuthRoute,
  next?: string | null,
  additionalParams?: Record<string, string>,
): string {
  const params = new URLSearchParams();

  const context = validateAuthContext(
    next,
    additionalParams?.draft,
  );

  // Reserved authentication parameters must always
  // pass through validation.

  if (additionalParams) {
    for (const [key, value] of Object.entries(
      additionalParams,
    )) {
      if (
        key !== "next" &&
        key !== "draft" &&
        value
      ) {
        params.set(key, value);
      }
    }
  }

  if (context.next) {
    params.set("next", context.next);
  }

  if (context.draft) {
    params.set("draft", context.draft);
  }

  const query = params.toString();

  return query
    ? `${route}?${query}`
    : route;
}

// =========================================================
// BUILD CONTEST PARTICIPATION REDIRECT
// =========================================================

export function getContestParticipationRedirect(
  slug: string,
): string | null {
  const normalizedSlug = slug.trim();

  if (
    !normalizedSlug ||
    !/^[a-zA-Z0-9_-]+$/.test(normalizedSlug)
  ) {
    return null;
  }

  return validateAuthRedirect(
    `/contests/${normalizedSlug}/participate`,
  );
}
