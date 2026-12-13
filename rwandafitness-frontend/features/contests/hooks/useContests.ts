// features/contests/hooks/useContests.ts

"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  ApiError,
  isPaginatedResponse,
} from "@/lib/api-client";

import {
  DEFAULT_CONTEST_LANGUAGE,
  DEFAULT_CONTEST_FILTER,
} from "../constants/contest.constants";

import type {
  ContestFilter,
} from "../constants/contest.constants";

import type {
  Contest,
  ContestLanguage,
} from "../types/contest.types";

import {
  contestService,
} from "../services/contest.service";

import {
  filterContests,
  getFeaturedContests,
} from "../utils/contest.utils";

// =========================================================
// CONFIGURATION
// =========================================================

const DEFAULT_PAGE_SIZE = 9;

const MAX_API_PAGES = 100;

const STATUS_REFRESH_INTERVAL_MS = 1000;

// =========================================================
// TYPES
// =========================================================

export interface UseContestsOptions {
  language?: ContestLanguage;
  initialFilter?: ContestFilter;
  pageSize?: number;
}

export interface UseContestsResult {
  contests: Contest[];
  filteredContests: Contest[];
  featuredContests: Contest[];
  visibleContests: Contest[];

  loading: boolean;
  refreshing: boolean;
  error: ApiError | null;

  filter: ContestFilter;
  setFilter: (filter: ContestFilter) => void;

  page: number;
  pageSize: number;
  totalPages: number;
  totalCount: number;
  filteredCount: number;

  hasPreviousPage: boolean;
  hasNextPage: boolean;

  goToPage: (page: number) => void;
  previousPage: () => void;
  nextPage: () => void;

  refresh: () => void;
}

// =========================================================
// LOAD ALL API PAGES
// =========================================================

async function fetchAllContests(
  language: ContestLanguage,
  signal: AbortSignal,
): Promise<Contest[]> {
  const contests = new Map<number, Contest>();

  let page = 1;

  while (page <= MAX_API_PAGES) {
    const response = await contestService.list({
      language,
      page,
      signal,
    });

    if (!isPaginatedResponse(response)) {
      return response;
    }

    for (const contest of response.results) {
      contests.set(contest.id, contest);
    }

    if (!response.next) {
      return Array.from(contests.values());
    }

    page += 1;
  }

  throw new ApiError(
    "Contest pagination limit exceeded.",
    0,
    "pagination_limit_exceeded",
  );
}

// =========================================================
// ERROR NORMALIZATION
// =========================================================

function normalizeError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error;
  }

  return new ApiError(
    "Unable to load contests.",
    0,
    "unexpected_error",
  );
}

// =========================================================
// HOOK
// =========================================================

export function useContests(
  options: UseContestsOptions = {},
): UseContestsResult {
  const {
    language = DEFAULT_CONTEST_LANGUAGE,
    initialFilter = DEFAULT_CONTEST_FILTER,
    pageSize: requestedPageSize = DEFAULT_PAGE_SIZE,
  } = options;

  const pageSize =
    Number.isSafeInteger(requestedPageSize) &&
    requestedPageSize > 0
      ? requestedPageSize
      : DEFAULT_PAGE_SIZE;

  // -------------------------------------------------------
  // STATE
  // -------------------------------------------------------

  const [contests, setContests] = useState<Contest[]>([]);

  const [loadedLanguage, setLoadedLanguage] =
    useState<ContestLanguage | null>(null);

  const [loading, setLoading] = useState(true);

  const [error, setError] =
    useState<ApiError | null>(null);

  const [filter, setFilterState] =
    useState<ContestFilter>(initialFilter);

  const [requestedPage, setRequestedPage] =
    useState(1);

  const [refreshKey, setRefreshKey] =
    useState(0);

  const [now, setNow] = useState(
    () => Date.now(),
  );

  // -------------------------------------------------------
  // LOAD CONTESTS
  // -------------------------------------------------------

  useEffect(() => {
    const controller = new AbortController();

    let active = true;

    async function loadContests() {
      setLoading(true);
      setError(null);

      try {
        const data = await fetchAllContests(
          language,
          controller.signal,
        );

        if (!active) {
          return;
        }

        setContests(data);
        setLoadedLanguage(language);
        setNow(Date.now());
      } catch (requestError) {
        if (
          !active ||
          controller.signal.aborted
        ) {
          return;
        }

        setError(normalizeError(requestError));
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadContests();

    return () => {
      active = false;
      controller.abort();
    };
  }, [language, refreshKey]);

  // -------------------------------------------------------
  // UPDATE TIME-BASED DISPLAY STATUSES
  // -------------------------------------------------------

  useEffect(() => {
    const interval = window.setInterval(() => {
      setNow(Date.now());
    }, STATUS_REFRESH_INTERVAL_MS);

    return () => {
      window.clearInterval(interval);
    };
  }, []);

  // -------------------------------------------------------
  // LANGUAGE-SAFE DATA
  // -------------------------------------------------------

  const availableContests = useMemo(
    () =>
      loadedLanguage === language
        ? contests
        : [],
    [contests, loadedLanguage, language],
  );

  // -------------------------------------------------------
  // FILTERED CONTESTS
  // -------------------------------------------------------

  const filteredContests = useMemo(
    () =>
      filterContests(
        availableContests,
        filter,
        now,
      ),
    [availableContests, filter, now],
  );

  // -------------------------------------------------------
  // FEATURED CONTESTS
  // -------------------------------------------------------

  const featuredContests = useMemo(
    () => getFeaturedContests(availableContests),
    [availableContests],
  );

  // -------------------------------------------------------
  // PAGINATION
  // -------------------------------------------------------

  const totalCount = availableContests.length;

  const filteredCount = filteredContests.length;

  const totalPages = Math.max(
    1,
    Math.ceil(filteredCount / pageSize),
  );

  const page = Math.min(
    requestedPage,
    totalPages,
  );

  const visibleContests = useMemo(() => {
    const start = (page - 1) * pageSize;

    return filteredContests.slice(
      start,
      start + pageSize,
    );
  }, [filteredContests, page, pageSize]);

  const hasPreviousPage = page > 1;

  const hasNextPage = page < totalPages;

  // -------------------------------------------------------
  // FILTER ACTION
  // -------------------------------------------------------

  const setFilter = useCallback(
    (nextFilter: ContestFilter) => {
      setFilterState(nextFilter);
      setRequestedPage(1);
    },
    [],
  );

  // -------------------------------------------------------
  // PAGINATION ACTIONS
  // -------------------------------------------------------

  const goToPage = useCallback(
    (nextPage: number) => {
      if (!Number.isSafeInteger(nextPage)) {
        return;
      }

      setRequestedPage(
        Math.min(
          Math.max(nextPage, 1),
          totalPages,
        ),
      );
    },
    [totalPages],
  );

  const previousPage = useCallback(() => {
    goToPage(page - 1);
  }, [goToPage, page]);

  const nextPage = useCallback(() => {
    goToPage(page + 1);
  }, [goToPage, page]);

  // -------------------------------------------------------
  // REFRESH ACTION
  // -------------------------------------------------------

  const refresh = useCallback(() => {
    setRefreshKey((previous) => previous + 1);
  }, []);

  // -------------------------------------------------------
  // LOADING STATES
  // -------------------------------------------------------

  const hasLoadedCurrentLanguage =
    loadedLanguage === language;

  const isInitialLoading =
    loading && !hasLoadedCurrentLanguage;

  const isRefreshing =
    loading && hasLoadedCurrentLanguage;

  // -------------------------------------------------------
  // RETURN
  // -------------------------------------------------------

  return {
    contests: availableContests,
    filteredContests,
    featuredContests,
    visibleContests,

    loading: isInitialLoading,
    refreshing: isRefreshing,
    error,

    filter,
    setFilter,

    page,
    pageSize,
    totalPages,
    totalCount,
    filteredCount,

    hasPreviousPage,
    hasNextPage,

    goToPage,
    previousPage,
    nextPage,

    refresh,
  };
}