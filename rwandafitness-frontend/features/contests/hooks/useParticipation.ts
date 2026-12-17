// features/contests/hooks/useParticipation.ts

"use client";

import {
  useCallback,
  useEffect,
  useState,
  useSyncExternalStore,
} from "react";

import {
  ApiError,
  getAuthToken,
} from "@/lib/api-client";

import {
  DEFAULT_CONTEST_LANGUAGE,
} from "../constants/contest.constants";

import type {
  ContestLanguage,
} from "../types/contest.types";

import type {
  MyParticipation,
  MyParticipationStatus,
} from "../types/participation.types";

import {
  participationService,
} from "../services/participation.service";

// =========================================================
// TYPES
// =========================================================

export interface UseParticipationOptions {
  slug: string;
  language?: ContestLanguage;
  enabled?: boolean;
}

export interface UseParticipationResult {
  authReady: boolean;
  isAuthenticated: boolean;

  loading: boolean;
  refreshing: boolean;
  checked: boolean;

  hasParticipated: boolean | null;
  participation: MyParticipation | null;

  error: ApiError | null;

  authenticationRequired: boolean;

  refresh: () => void;
}

interface ParticipationRequestState {
  slug: string;
  language: ContestLanguage;
  token: string;

  data: MyParticipationStatus | null;

  loading: boolean;
  error: ApiError | null;
}

// =========================================================
// AUTHENTICATION SUBSCRIPTION
// =========================================================

function subscribeToAuth(
  callback: () => void,
): () => void {
  window.addEventListener(
    "auth-changed",
    callback,
  );

  window.addEventListener(
    "storage",
    callback,
  );

  window.addEventListener(
    "focus",
    callback,
  );

  return () => {
    window.removeEventListener(
      "auth-changed",
      callback,
    );

    window.removeEventListener(
      "storage",
      callback,
    );

    window.removeEventListener(
      "focus",
      callback,
    );
  };
}

function getServerAuthSnapshot(): undefined {
  return undefined;
}

// =========================================================
// ERROR NORMALIZATION
// =========================================================

function normalizeError(
  error: unknown,
): ApiError {
  if (error instanceof ApiError) {
    return error;
  }

  return new ApiError(
    "Unable to load participation.",
    0,
    "unexpected_error",
  );
}

// =========================================================
// HOOK
// =========================================================

export function useParticipation({
  slug,
  language = DEFAULT_CONTEST_LANGUAGE,
  enabled = true,
}: UseParticipationOptions): UseParticipationResult {

  // =======================================================
  // AUTHENTICATION
  // =======================================================

  const token = useSyncExternalStore<
    string | null | undefined
  >(
    subscribeToAuth,
    getAuthToken,
    getServerAuthSnapshot,
  );

  const authReady = token !== undefined;

  const isAuthenticated = Boolean(token);

  const normalizedSlug = slug.trim();

  const shouldFetch =
    enabled &&
    authReady &&
    isAuthenticated &&
    normalizedSlug.length > 0;

  // =======================================================
  // STATE
  // =======================================================

  const [state, setState] =
    useState<ParticipationRequestState | null>(
      null,
    );

  const [refreshKey, setRefreshKey] =
    useState(0);

  // =======================================================
  // REQUEST IDENTITY
  // =======================================================

  const isCurrentRequest =
    shouldFetch &&
    state !== null &&
    state.slug === normalizedSlug &&
    state.language === language &&
    state.token === token;

  const currentState =
    isCurrentRequest ? state : null;

  const data = currentState?.data ?? null;

  const error = currentState?.error ?? null;

  // =======================================================
  // LOADING STATUS
  // =======================================================

  const loading =
    shouldFetch &&
    (
      !currentState ||
      (
        currentState.loading &&
        !data
      )
    );

  const refreshing =
    shouldFetch &&
    currentState?.loading === true &&
    data !== null;

  const checked =
    shouldFetch &&
    currentState !== null &&
    !currentState.loading &&
    error === null &&
    data !== null;

  // =======================================================
  // MANUAL REFRESH
  // =======================================================

  const refresh = useCallback(() => {
    setRefreshKey(
      (previous) => previous + 1,
    );
  }, []);

  // =======================================================
  // FETCH PARTICIPATION
  // =======================================================

  useEffect(() => {
    if (!shouldFetch || !token) {
      return;
    }

    const requestToken = token;

    const controller = new AbortController();

    let active = true;

    function isRequestActive(): boolean {
      return (
        active &&
        !controller.signal.aborted &&
        getAuthToken() === requestToken
      );
    }

    async function loadParticipation() {

      // ---------------------------------------------------
      // START REQUEST
      // ---------------------------------------------------

      setState((previous) => {
        const sameRequest =
          previous !== null &&
          previous.slug === normalizedSlug &&
          previous.language === language &&
          previous.token === requestToken;

        return {
          slug: normalizedSlug,
          language,
          token: requestToken,

          data: sameRequest
            ? previous.data
            : null,

          loading: true,
          error: null,
        };
      });

      try {

        // -------------------------------------------------
        // LOAD PARTICIPATION STATUS
        // -------------------------------------------------

        const result =
          await participationService.getMyParticipation(
            normalizedSlug,
            {
              language,
              signal: controller.signal,
              token: requestToken,
            },
          );

        if (!isRequestActive()) {
          return;
        }

        setState({
          slug: normalizedSlug,
          language,
          token: requestToken,

          data: result,

          loading: false,
          error: null,
        });

      } catch (caughtError: unknown) {

        if (!isRequestActive()) {
          return;
        }

        const normalizedError =
          normalizeError(caughtError);

        // -------------------------------------------------
        // NEVER TREAT AN ERROR AS "NOT PARTICIPATED"
        // -------------------------------------------------

        setState({
          slug: normalizedSlug,
          language,
          token: requestToken,

          data: null,

          loading: false,
          error: normalizedError,
        });
      }
    }

    void loadParticipation();

    // -----------------------------------------------------
    // CLEANUP
    // -----------------------------------------------------

    return () => {
      active = false;
      controller.abort();
    };

  }, [
    shouldFetch,
    normalizedSlug,
    language,
    token,
    refreshKey,
  ]);

  // =======================================================
  // PARTICIPATION INFORMATION
  // =======================================================

  const hasParticipated =
    data?.has_participated ?? null;

  const participation =
    data?.has_participated === true
      ? data.participation
      : null;

  // =======================================================
  // AUTHENTICATION REQUIRED
  // =======================================================

  const authenticationRequired =
    authReady &&
    (
      !isAuthenticated ||
      error?.isUnauthorized === true
    );

  // =======================================================
  // PUBLIC RESULT
  // =======================================================

  return {
    authReady,
    isAuthenticated,

    loading,
    refreshing,
    checked,

    hasParticipated,
    participation,

    error,

    authenticationRequired,

    refresh,
  };
}