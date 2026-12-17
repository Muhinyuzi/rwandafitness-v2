// features/contests/hooks/useMyParticipations.ts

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
  type ApiListResponse,
} from "@/lib/api-client";

import {
  DEFAULT_CONTEST_LANGUAGE,
} from "../constants/contest.constants";

import type {
  ContestLanguage,
} from "../types/contest.types";

import type {
  MyParticipation,
} from "../types/participation.types";

import {
  participationService,
} from "../services/participation.service";


// =========================================================
// CONFIGURATION
// =========================================================

const PAGE_SIZE = 12;


// =========================================================
// TYPES
// =========================================================

export interface UseMyParticipationsOptions {
  language?: ContestLanguage;
  enabled?: boolean;
}

export interface UseMyParticipationsResult {
  authReady: boolean;
  isAuthenticated: boolean;
  authenticationRequired: boolean;

  participations: MyParticipation[];

  loading: boolean;
  refreshing: boolean;
  checked: boolean;
  isEmpty: boolean;

  error: ApiError | null;

  page: number;
  pageSize: number;
  totalCount: number;
  totalPages: number;

  hasNextPage: boolean;
  hasPreviousPage: boolean;

  goToPage: (page: number) => void;
  nextPage: () => void;
  previousPage: () => void;

  refresh: () => void;
}

interface ParticipationPageData {
  results: MyParticipation[];
  count: number;
  hasNext: boolean;
  hasPrevious: boolean;
  paginated: boolean;
}

interface RequestState {
  token: string;
  generation: number;
  language: ContestLanguage;
  page: number;

  data: ParticipationPageData | null;

  loading: boolean;
  error: ApiError | null;
}

interface NavigationState {
  token: string | null | undefined;
  language: ContestLanguage;
  enabled: boolean;
  generation: number;
  page: number;
}


// =========================================================
// AUTHENTICATION SUBSCRIPTION
// =========================================================

function subscribeToAuth(
  callback: () => void,
): () => void {
  window.addEventListener("auth-changed", callback);
  window.addEventListener("storage", callback);
  window.addEventListener("focus", callback);

  return () => {
    window.removeEventListener("auth-changed", callback);
    window.removeEventListener("storage", callback);
    window.removeEventListener("focus", callback);
  };
}

function getServerAuthSnapshot(): undefined {
  return undefined;
}


// =========================================================
// ERROR NORMALIZATION
// =========================================================

function normalizeError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error;
  }

  return new ApiError(
    "Unable to load participations.",
    0,
    "unexpected_error",
  );
}

function invalidResponse(): ApiError {
  return new ApiError(
    "Invalid participations response.",
    200,
    "invalid_response",
  );
}


// =========================================================
// RESPONSE VALIDATION
// =========================================================

function isParticipation(
  value: unknown,
): value is MyParticipation {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value)
  ) {
    return false;
  }

  const item = value as Record<string, unknown>;

  return (
    typeof item.id === "number" &&
    Number.isSafeInteger(item.id) &&
    item.id > 0 &&

    typeof item.contest_id === "number" &&
    Number.isSafeInteger(item.contest_id) &&
    item.contest_id > 0 &&

    typeof item.contest_slug === "string" &&
    item.contest_slug.trim().length > 0 &&

    typeof item.contest_title === "string" &&
    typeof item.submitted_at === "string" &&
    typeof item.results_available === "boolean" &&
    typeof item.results_are_finalized === "boolean"
  );
}

function normalizeResponse(
  response: ApiListResponse<MyParticipation>,
): ParticipationPageData {

  // -------------------------------------------------------
  // LEGACY NON-PAGINATED RESPONSE
  // -------------------------------------------------------

  if (Array.isArray(response)) {
    if (!response.every(isParticipation)) {
      throw invalidResponse();
    }

    return {
      results: response,
      count: response.length,
      hasNext: false,
      hasPrevious: false,
      paginated: false,
    };
  }

  // -------------------------------------------------------
  // PAGINATED RESPONSE
  // -------------------------------------------------------

  if (
    typeof response !== "object" ||
    response === null ||

    !Number.isSafeInteger(response.count) ||
    response.count < 0 ||

    !Array.isArray(response.results) ||
    !response.results.every(isParticipation) ||

    response.results.length > PAGE_SIZE ||
    response.results.length > response.count ||

    (
      response.next !== null &&
      (
        typeof response.next !== "string" ||
        response.next.trim().length === 0
      )
    ) ||

    (
      response.previous !== null &&
      (
        typeof response.previous !== "string" ||
        response.previous.trim().length === 0
      )
    )
  ) {
    throw invalidResponse();
  }

  return {
    results: response.results,
    count: response.count,
    hasNext: response.next !== null,
    hasPrevious: response.previous !== null,
    paginated: true,
  };
}


// =========================================================
// HOOK
// =========================================================

export function useMyParticipations({
  language = DEFAULT_CONTEST_LANGUAGE,
  enabled = true,
}: UseMyParticipationsOptions = {}): UseMyParticipationsResult {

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

  const shouldFetch =
    enabled &&
    authReady &&
    isAuthenticated;


  // =======================================================
  // NAVIGATION STATE
  // =======================================================

  const [navigation, setNavigation] =
    useState<NavigationState>({
      token,
      language,
      enabled,
      generation: 0,
      page: 1,
    });

  const navigationChanged =
    navigation.token !== token ||
    navigation.language !== language ||
    navigation.enabled !== enabled;

  const currentNavigation: NavigationState =
    navigationChanged
      ? {
          token,
          language,
          enabled,
          generation: navigation.generation + 1,
          page: 1,
        }
      : navigation;

  if (navigationChanged) {
    setNavigation(currentNavigation);
  }

  const page = currentNavigation.page;
  const generation = currentNavigation.generation;


  // =======================================================
  // REQUEST STATE
  // =======================================================

  const [state, setState] =
    useState<RequestState | null>(null);

  const [refreshKey, setRefreshKey] =
    useState(0);


  // =======================================================
  // REQUEST IDENTITY
  // =======================================================

  const isCurrentRequest =
    shouldFetch &&
    state !== null &&
    state.token === token &&
    state.generation === generation &&
    state.language === language &&
    state.page === page;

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
      currentState === null ||
      (
        currentState.loading &&
        data === null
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
  // PAGINATION INFORMATION
  // =======================================================

  const participations = data?.results ?? [];

  const totalCount = data?.count ?? 0;

  const totalPages =
    data === null || totalCount === 0
      ? 0
      : data.paginated
        ? Math.ceil(totalCount / PAGE_SIZE)
        : 1;

  const hasNextPage = data?.hasNext ?? false;

  const hasPreviousPage =
    data?.hasPrevious ?? false;

  const isEmpty =
    checked && totalCount === 0;


  // =======================================================
  // MANUAL REFRESH
  // =======================================================

  const refresh = useCallback(() => {
    setRefreshKey((previous) => previous + 1);
  }, []);


  // =======================================================
  // PAGE NAVIGATION
  // =======================================================

  const goToPage = useCallback(
    (requestedPage: number) => {

      if (
        !shouldFetch ||
        getAuthToken() !== token ||
        loading ||
        refreshing ||
        !Number.isSafeInteger(requestedPage) ||
        requestedPage < 1 ||
        requestedPage > Math.max(1, totalPages) ||
        requestedPage === page
      ) {
        return;
      }

      setNavigation((previous) => {

        if (
          previous.token !== token ||
          previous.generation !== generation ||
          previous.language !== language
        ) {
          return previous;
        }

        return {
          ...previous,
          page: requestedPage,
        };
      });
    },
    [
      shouldFetch,
      token,
      generation,
      language,
      loading,
      refreshing,
      totalPages,
      page,
    ],
  );

  const nextPage = useCallback(() => {
    if (hasNextPage) {
      goToPage(page + 1);
    }
  }, [
    hasNextPage,
    goToPage,
    page,
  ]);

  const previousPage = useCallback(() => {
    if (hasPreviousPage) {
      goToPage(page - 1);
    }
  }, [
    hasPreviousPage,
    goToPage,
    page,
  ]);


  // =======================================================
  // FETCH PARTICIPATIONS
  // =======================================================

  useEffect(() => {

    if (!shouldFetch || !token) {
      setState(null);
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

    async function loadParticipations() {

      // ---------------------------------------------------
      // START REQUEST
      // ---------------------------------------------------

      if (!isRequestActive()) {
        return;
      }

      setState((previous) => {

        const sameRequest =
          previous !== null &&
          previous.token === requestToken &&
          previous.generation === generation &&
          previous.language === language &&
          previous.page === page;

        return {
          token: requestToken,
          generation,
          language,
          page,

          data: sameRequest
            ? previous.data
            : null,

          loading: true,
          error: null,
        };
      });

      try {

        // -------------------------------------------------
        // LOAD PERSONAL HISTORY
        // -------------------------------------------------

        const response =
          await participationService.listMyParticipations({
            language,
            page,
            token: requestToken,
            signal: controller.signal,
          });

        if (!isRequestActive()) {
          return;
        }

        const result = normalizeResponse(response);

        // -------------------------------------------------
        // SUCCESS
        // -------------------------------------------------

        setState({
          token: requestToken,
          generation,
          language,
          page,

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
        // PAGE NO LONGER AVAILABLE
        // -------------------------------------------------

        if (
          normalizedError.isNotFound &&
          page > 1
        ) {
          setNavigation((previous) => {

            if (
              previous.token !== requestToken ||
              previous.generation !== generation ||
              previous.language !== language ||
              previous.page !== page
            ) {
              return previous;
            }

            return {
              ...previous,
              page: 1,
            };
          });

          return;
        }

        // -------------------------------------------------
        // ERROR
        // -------------------------------------------------

        setState({
          token: requestToken,
          generation,
          language,
          page,

          data: null,

          loading: false,
          error: normalizedError,
        });
      }
    }

    void loadParticipations();

    // -----------------------------------------------------
    // CLEANUP
    // -----------------------------------------------------

    return () => {
      active = false;
      controller.abort();
    };

  }, [
    shouldFetch,
    token,
    generation,
    language,
    page,
    refreshKey,
  ]);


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
    authenticationRequired,

    participations,

    loading,
    refreshing,
    checked,
    isEmpty,

    error,

    page,
    pageSize: PAGE_SIZE,
    totalCount,
    totalPages,

    hasNextPage,
    hasPreviousPage,

    goToPage,
    nextPage,
    previousPage,

    refresh,
  };
}