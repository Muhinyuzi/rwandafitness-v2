
"use client";

import {
  useCallback,
  useEffect,
  useState,
} from "react";

import {
  ApiError,
  apiClient,
  getAuthToken,
} from "@/lib/api-client";

// =========================================================
// TYPES
// =========================================================

export interface QuizAuthenticatedUser {
  id: number;
  is_active: boolean;
  email_verified: boolean;
}

export type QuizIdentity =
  | {
      status: "loading";
    }
  | {
      status: "guest";
    }
  | {
      status: "authenticated";
      userId: number;
    }
  | {
      status: "error";
      error: ApiError;
    };

export interface UseQuizIdentityOptions {
  sessionToken: string | null | undefined;
}

export interface UseQuizIdentityResult {
  identity: QuizIdentity;

  isReady: boolean;
  isLoading: boolean;
  isGuest: boolean;
  isAuthenticated: boolean;

  userId: number | null;
  error: ApiError | null;

  refresh: () => void;
}

interface IdentitySnapshot {
  token: string;
  identity: QuizIdentity;
}

// =========================================================
// CONSTANTS
// =========================================================

const ME_ENDPOINT = "/api/auth/me/";

const LOADING_IDENTITY: QuizIdentity = {
  status: "loading",
};

const GUEST_IDENTITY: QuizIdentity = {
  status: "guest",
};

// =========================================================
// RESPONSE VALIDATION
// =========================================================

function isValidAuthenticatedUser(
  value: unknown,
): value is QuizAuthenticatedUser {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value)
  ) {
    return false;
  }

  const user =
    value as Partial<QuizAuthenticatedUser>;

  return (
    typeof user.id === "number" &&
    Number.isSafeInteger(user.id) &&
    user.id > 0 &&
    typeof user.is_active === "boolean" &&
    typeof user.email_verified === "boolean"
  );
}

// =========================================================
// ERROR NORMALIZATION
// =========================================================

function normalizeIdentityError(
  error: unknown,
): ApiError {
  if (error instanceof ApiError) {
    return error;
  }

  return new ApiError(
    "Unable to verify the authenticated user.",
    0,
    "identity_verification_failed",
  );
}

// =========================================================
// HOOK
// =========================================================

export function useQuizIdentity({
  sessionToken,
}: UseQuizIdentityOptions): UseQuizIdentityResult {

  // =======================================================
  // STATE
  // =======================================================

  const [snapshot, setSnapshot] =
    useState<IdentitySnapshot | null>(null);

  const [refreshVersion, setRefreshVersion] =
    useState(0);

  // =======================================================
  // REFRESH
  // =======================================================

  const refresh = useCallback(() => {
    setSnapshot(null);

    setRefreshVersion(
      (previous) => previous + 1,
    );
  }, []);

  // =======================================================
  // RESOLVE AUTHENTICATED IDENTITY
  // =======================================================

  useEffect(() => {
    if (!sessionToken) {
      setSnapshot(null);
      return;
    }

    const expectedToken = sessionToken;

    const controller = new AbortController();

    let cancelled = false;

    function isCurrentSession(): boolean {
      return (
        !cancelled &&
        !controller.signal.aborted &&
        getAuthToken() === expectedToken
      );
    }

    function publish(
      identity: QuizIdentity,
    ): void {
      if (!isCurrentSession()) {
        return;
      }

      setSnapshot({
        token: expectedToken,
        identity,
      });
    }

    async function resolveIdentity(): Promise<void> {
      if (!isCurrentSession()) {
        return;
      }

      publish(LOADING_IDENTITY);

      try {
        const user =
          await apiClient.get<unknown>(
            ME_ENDPOINT,
            {
              auth: "required",
              token: expectedToken,
              signal: controller.signal,
            },
          );

        // Authentication may have changed while
        // the request was in progress.

        if (!isCurrentSession()) {
          return;
        }

        // Validate the essential response fields.

        if (!isValidAuthenticatedUser(user)) {
          throw new ApiError(
            "Invalid authenticated user response.",
            200,
            "invalid_response",
          );
        }

        // Inactive accounts cannot own an active
        // authenticated quiz session.

        if (!user.is_active) {
          throw new ApiError(
            "This account is inactive.",
            403,
            "inactive_account",
          );
        }

        // Email verification is mandatory.

        if (!user.email_verified) {
          throw new ApiError(
            "Email verification is required.",
            403,
            "email_not_verified",
          );
        }

        publish({
          status: "authenticated",
          userId: user.id,
        });

      } catch (error: unknown) {
        if (!isCurrentSession()) {
          return;
        }

        if (
          error instanceof Error &&
          error.name === "AbortError"
        ) {
          return;
        }

        publish({
          status: "error",
          error: normalizeIdentityError(error),
        });
      }
    }

    void resolveIdentity();

    return () => {
      cancelled = true;
      controller.abort();
    };

  }, [
    sessionToken,
    refreshVersion,
  ]);

  // =======================================================
  // CURRENT IDENTITY
  //
  // Never expose a snapshot belonging to a previous token.
  // =======================================================

  let identity: QuizIdentity;

  if (sessionToken === undefined) {
    identity = LOADING_IDENTITY;

  } else if (sessionToken === null) {
    identity = GUEST_IDENTITY;

  } else if (
    snapshot === null ||
    snapshot.token !== sessionToken
  ) {
    identity = LOADING_IDENTITY;

  } else {
    identity = snapshot.identity;
  }

  // =======================================================
  // DERIVED STATE
  // =======================================================

  const isLoading =
    identity.status === "loading";

  const isGuest =
    identity.status === "guest";

  const isAuthenticated =
    identity.status === "authenticated";

  const isReady =
    isGuest || isAuthenticated;

  const userId =
    identity.status === "authenticated"
      ? identity.userId
      : null;

  const error =
    identity.status === "error"
      ? identity.error
      : null;

  // =======================================================
  // PUBLIC RESULT
  // =======================================================

  return {
    identity,

    isReady,
    isLoading,
    isGuest,
    isAuthenticated,

    userId,
    error,

    refresh,
  };
}
