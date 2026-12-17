// features/contests/hooks/useOfficialWinners.ts

"use client";

import {
  useCallback,
  useEffect,
  useState,
} from "react";

import {
  ApiError,
} from "@/lib/api-client";

import {
  DEFAULT_CONTEST_LANGUAGE,
} from "../constants/contest.constants";

import type {
  ContestLanguage,
} from "../types/contest.types";

import type {
  ContestWinners,
  OfficialWinnersResponse,
  PublicWinner,
  PublicWinnerPrize,
  PublicWinnerSponsor,
} from "../types/winner.types";

import {
  winnerService,
} from "../services/winner.service";


// =========================================================
// CONFIGURATION
// =========================================================

const PAGE_SIZE = 12;


// =========================================================
// TYPES
// =========================================================

export interface UseOfficialWinnersOptions {
  language?: ContestLanguage;
  enabled?: boolean;
}

export interface UseOfficialWinnersResult {
  contests: ContestWinners[];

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

interface OfficialWinnersPageData {
  results: ContestWinners[];
  count: number;
  hasNext: boolean;
  hasPrevious: boolean;
}

interface RequestState {
  generation: number;
  language: ContestLanguage;
  page: number;

  data: OfficialWinnersPageData | null;

  loading: boolean;
  error: ApiError | null;
}

interface NavigationState {
  language: ContestLanguage;
  enabled: boolean;
  generation: number;
  page: number;
}


// =========================================================
// ERROR NORMALIZATION
// =========================================================

function normalizeError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error;
  }

  return new ApiError(
    "Unable to load official winners.",
    0,
    "unexpected_error",
  );
}

function invalidResponse(): ApiError {
  return new ApiError(
    "Invalid official winners response.",
    200,
    "invalid_response",
  );
}


// =========================================================
// VALIDATION HELPERS
// =========================================================

function isRecord(
  value: unknown,
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function isPositiveInteger(
  value: unknown,
): value is number {
  return (
    typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value > 0
  );
}

function isNonEmptyString(
  value: unknown,
): value is string {
  return (
    typeof value === "string" &&
    value.trim().length > 0
  );
}

function isDateString(
  value: unknown,
): value is string {
  return (
    isNonEmptyString(value) &&
    Number.isFinite(Date.parse(value))
  );
}

function isPaginationLink(
  value: unknown,
): value is string | null {
  return (
    value === null ||
    isNonEmptyString(value)
  );
}


// =========================================================
// SPONSOR VALIDATION
// =========================================================

function isPublicWinnerSponsor(
  value: unknown,
): value is PublicWinnerSponsor {
  if (!isRecord(value)) {
    return false;
  }

  return (
    isPositiveInteger(value.id) &&
    typeof value.name === "string"
  );
}


// =========================================================
// PRIZE VALIDATION
// =========================================================

function isPublicWinnerPrize(
  value: unknown,
): value is PublicWinnerPrize {
  if (!isRecord(value)) {
    return false;
  }

  return (
    isPositiveInteger(value.id) &&

    typeof value.name === "string" &&

    (
      value.image === null ||
      isNonEmptyString(value.image)
    ) &&

    (
      value.sponsor === null ||
      isPublicWinnerSponsor(value.sponsor)
    )
  );
}


// =========================================================
// WINNER VALIDATION
// =========================================================

function isPublicWinner(
  value: unknown,
): value is PublicWinner {
  if (!isRecord(value)) {
    return false;
  }

  return (
    isPositiveInteger(value.id) &&

    isNonEmptyString(value.winner_name) &&

    isPublicWinnerPrize(value.prize) &&

    typeof value.is_delivered === "boolean" &&

    isDateString(value.published_at)
  );
}


// =========================================================
// CONTEST WINNERS VALIDATION
// =========================================================

function isContestWinners(
  value: unknown,
): value is ContestWinners {
  if (!isRecord(value)) {
    return false;
  }

  return (
    isNonEmptyString(value.contest_slug) &&

    typeof value.contest_title === "string" &&

    value.contest_status === "completed" &&

    typeof value.results_are_finalized === "boolean" &&

    (
      value.results_are_finalized
        ? isDateString(value.results_finalized_at)
        : value.results_finalized_at === null
    ) &&

    Array.isArray(value.winners) &&

    value.winners.length > 0 &&

    value.winners.every(isPublicWinner)
  );
}


// =========================================================
// RESPONSE NORMALIZATION
// =========================================================

function normalizeResponse(
  response: OfficialWinnersResponse,
): OfficialWinnersPageData {

  if (
    typeof response !== "object" ||
    response === null ||
    Array.isArray(response) ||

    !Number.isSafeInteger(response.count) ||
    response.count < 0 ||

    !Array.isArray(response.results) ||
    !response.results.every(isContestWinners) ||

    response.results.length > PAGE_SIZE ||
    response.results.length > response.count ||

    !isPaginationLink(response.next) ||
    !isPaginationLink(response.previous)
  ) {
    throw invalidResponse();
  }

  return {
    results: response.results,
    count: response.count,
    hasNext: response.next !== null,
    hasPrevious: response.previous !== null,
  };
}


// =========================================================
// HOOK
// =========================================================

export function useOfficialWinners({
  language = DEFAULT_CONTEST_LANGUAGE,
  enabled = true,
}: UseOfficialWinnersOptions = {}): UseOfficialWinnersResult {

  // =======================================================
  // NAVIGATION STATE
  // =======================================================

  const [navigation, setNavigation] =
    useState<NavigationState>({
      language,
      enabled,
      generation: 0,
      page: 1,
    });

  const navigationChanged =
    navigation.language !== language ||
    navigation.enabled !== enabled;

  const currentNavigation: NavigationState =
    navigationChanged
      ? {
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
    enabled &&
    state !== null &&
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
    enabled &&
    (
      currentState === null ||
      (
        currentState.loading &&
        data === null
      )
    );

  const refreshing =
    enabled &&
    currentState?.loading === true &&
    data !== null;

  const checked =
    enabled &&
    currentState !== null &&
    !currentState.loading &&
    error === null &&
    data !== null;


  // =======================================================
  // PAGINATION INFORMATION
  // =======================================================

  const contests = data?.results ?? [];

  const totalCount = data?.count ?? 0;

  const totalPages =
    data === null || totalCount === 0
      ? 0
      : Math.ceil(totalCount / PAGE_SIZE);

  const hasNextPage =
    data?.hasNext ?? false;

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
        !enabled ||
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
          previous.generation !== generation ||
          previous.language !== language ||
          !previous.enabled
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
      enabled,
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
  // FETCH OFFICIAL WINNERS
  // =======================================================

  useEffect(() => {

    if (!enabled) {
      setState(null);
      return;
    }

    const controller = new AbortController();

    let active = true;

    function isRequestActive(): boolean {
      return (
        active &&
        !controller.signal.aborted
      );
    }

    async function loadOfficialWinners() {

      // ---------------------------------------------------
      // START REQUEST
      // ---------------------------------------------------

      if (!isRequestActive()) {
        return;
      }

      setState((previous) => {

        const sameRequest =
          previous !== null &&
          previous.generation === generation &&
          previous.language === language &&
          previous.page === page;

        return {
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
        // LOAD PUBLIC WINNERS
        // -------------------------------------------------

        const response =
          await winnerService.getOfficialWinners({
            language,
            page,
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
              previous.generation !== generation ||
              previous.language !== language ||
              previous.page !== page ||
              !previous.enabled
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
          generation,
          language,
          page,

          data: null,

          loading: false,
          error: normalizedError,
        });
      }
    }

    void loadOfficialWinners();

    // -----------------------------------------------------
    // CLEANUP
    // -----------------------------------------------------

    return () => {
      active = false;
      controller.abort();
    };

  }, [
    enabled,
    generation,
    language,
    page,
    refreshKey,
  ]);


  // =======================================================
  // PUBLIC RESULT
  // =======================================================

  return {
    contests,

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