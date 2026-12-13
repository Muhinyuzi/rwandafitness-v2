// features/contests/hooks/useContest.ts

"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {ApiError} from "@/lib/api-client";

import {
  DEFAULT_CONTEST_LANGUAGE,
  COUNTDOWN_INTERVAL_MS,
  type ContestDisplayStatus,
} from "../constants/contest.constants";

import type {
  ContestDetail,
  ContestLanguage,
} from "../types/contest.types";

import {contestService} from "../services/contest.service";

import {
  canParticipateInContest,
  getContestDisplayStatus,
  parseContestDate,
} from "../utils/contest.utils";

// =========================================================
// TYPES
// =========================================================

export interface UseContestOptions {
  slug: string;
  language?: ContestLanguage;

  initialContest?: ContestDetail | null;
  initialNow?: number;
}

export interface UseContestResult {
  contest: ContestDetail | null;

  loading: boolean;
  refreshing: boolean;
  error: ApiError | null;

  notFound: boolean;

  displayStatus: ContestDisplayStatus | null;
  canParticipate: boolean;

  refresh: () => void;
}

interface ContestRequestState {
  key: string;
  contest: ContestDetail | null;
  loading: boolean;
  error: ApiError | null;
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
    "Unable to load contest.",
    0,
    "unexpected_error",
  );
}

// =========================================================
// HOOK
// =========================================================

export function useContest({
  slug,
  language = DEFAULT_CONTEST_LANGUAGE,
  initialContest = null,
  initialNow,
}: UseContestOptions): UseContestResult {

  // =======================================================
  // REQUEST IDENTITY
  // =======================================================

  const normalizedSlug = slug.trim();

  const requestKey =
    `${language}:${normalizedSlug}`;

  // =======================================================
  // INITIAL SERVER DATA
  // =======================================================

  const [initialData] = useState(() => {
    const validContest =
      initialContest &&
      initialContest.slug === normalizedSlug
        ? initialContest
        : null;

    return {
      key: requestKey,
      contest: validContest,
    };
  });

  const initialRequestKeyRef =
    useRef<string | null>(
      initialData.contest
        ? initialData.key
        : null,
    );

  // =======================================================
  // STATE
  // =======================================================

  const [state, setState] =
    useState<ContestRequestState>(() => ({
      key: initialData.contest
        ? initialData.key
        : "",

      contest: initialData.contest,

      loading: initialData.contest === null,

      error: null,
    }));

  const [refreshKey, setRefreshKey] =
    useState(0);

  const [now, setNow] = useState(
    () =>
      typeof initialNow === "number" &&
      Number.isFinite(initialNow)
        ? initialNow
        : Date.now(),
  );

  const refreshedBoundaryRef =
    useRef<Set<string>>(new Set());

  // =======================================================
  // CURRENT REQUEST STATE
  // =======================================================

  const isCurrentRequest =
    state.key === requestKey;

  const contest = isCurrentRequest
    ? state.contest
    : null;

  const error = isCurrentRequest
    ? state.error
    : null;

  const loading =
    !isCurrentRequest ||
    (state.loading && !contest);

  const refreshing =
    isCurrentRequest &&
    state.loading &&
    contest !== null;

  // =======================================================
  // MANUAL REFRESH
  // =======================================================

  const refresh = useCallback(() => {
    setRefreshKey(
      (previous) => previous + 1,
    );
  }, []);

  // =======================================================
  // FETCH CONTEST
  // =======================================================

  useEffect(() => {

    // -----------------------------------------------------
    // Skip the initial client request when valid server
    // data is already available.
    //
    // Keep this condition stable during React Strict Mode.
    // -----------------------------------------------------

    if (
      refreshKey === 0 &&
      initialRequestKeyRef.current === requestKey
    ) {
      return;
    }

    // Once a different request is needed, the original
    // server snapshot must no longer suppress fetching.

    initialRequestKeyRef.current = null;

    const controller = new AbortController();

    let active = true;

    async function loadContest() {
      if (!normalizedSlug) {
        setState({
          key: requestKey,
          contest: null,
          loading: false,
          error: new ApiError(
            "Contest not found.",
            404,
            "contest_not_found",
          ),
        });

        return;
      }

      setState((previous) => ({
        key: requestKey,

        contest:
          previous.key === requestKey
            ? previous.contest
            : null,

        loading: true,
        error: null,
      }));

      try {
        const result =
          await contestService.getBySlug(
            normalizedSlug,
            {
              language,
              signal: controller.signal,
            },
          );

        if (
          !active ||
          controller.signal.aborted
        ) {
          return;
        }

        setState({
          key: requestKey,
          contest: result,
          loading: false,
          error: null,
        });

        setNow(Date.now());

      } catch (caughtError: unknown) {
        if (
          !active ||
          controller.signal.aborted
        ) {
          return;
        }

        const normalizedError =
          normalizeError(caughtError);

        setState((previous) => ({
          key: requestKey,

          contest:
            normalizedError.isNotFound ||
            normalizedError.isForbidden ||
            normalizedError.isUnauthorized
              ? null
              : previous.key === requestKey
                ? previous.contest
                : null,

          loading: false,
          error: normalizedError,
        }));
      }
    }

    void loadContest();

    return () => {
      active = false;
      controller.abort();
    };

  }, [
    normalizedSlug,
    language,
    requestKey,
    refreshKey,
  ]);

  // =======================================================
  // RESET AUTOMATIC REFRESH TRACKING
  // =======================================================

  useEffect(() => {
    refreshedBoundaryRef.current.clear();
  }, [requestKey]);

  // =======================================================
  // SYNCHRONIZE CLIENT CLOCK
  // =======================================================

  useEffect(() => {
    setNow(Date.now());
  }, []);

  // =======================================================
  // LIVE CLOCK
  // =======================================================

  const shouldTrackTime =
    contest?.status === "published";

  useEffect(() => {
    if (!shouldTrackTime) {
      return;
    }

    const intervalId = window.setInterval(
      () => {
        setNow(Date.now());
      },
      COUNTDOWN_INTERVAL_MS,
    );

    return () => {
      window.clearInterval(intervalId);
    };

  }, [shouldTrackTime]);

  // =======================================================
  // AUTOMATIC STATUS REFRESH
  // =======================================================

  useEffect(() => {
    if (
      !contest ||
      contest.status !== "published" ||
      loading ||
      refreshing ||
      error
    ) {
      return;
    }

    const startsAt = parseContestDate(
      contest.starts_at,
    );

    const endsAt = parseContestDate(
      contest.ends_at,
    );

    if (
      !startsAt ||
      !endsAt ||
      endsAt.getTime() <= startsAt.getTime()
    ) {
      return;
    }

    const startTime = startsAt.getTime();
    const endTime = endsAt.getTime();

    let boundaryKey: string | null = null;

    // -----------------------------------------------------
    // Contest has ended but API still reports it as open.
    // -----------------------------------------------------

    if (
      now >= endTime &&
      contest.is_open
    ) {
      boundaryKey =
        `${requestKey}:end:${endTime}`;
    }

    // -----------------------------------------------------
    // Contest has started but API data is still outdated.
    // -----------------------------------------------------

    else if (
      now >= startTime &&
      now < endTime &&
      !contest.is_open
    ) {
      boundaryKey =
        `${requestKey}:start:${startTime}`;
    }

    if (!boundaryKey) {
      return;
    }

    if (
      refreshedBoundaryRef.current.has(
        boundaryKey,
      )
    ) {
      return;
    }

    refreshedBoundaryRef.current.add(
      boundaryKey,
    );

    refresh();

  }, [
    contest,
    now,
    requestKey,
    loading,
    refreshing,
    error,
    refresh,
  ]);

  // =======================================================
  // DISPLAY STATUS
  // =======================================================

  const displayStatus = useMemo(
    (): ContestDisplayStatus | null => {
      if (!contest) {
        return null;
      }

      return getContestDisplayStatus(
        contest,
        now,
      );
    },
    [contest, now],
  );

  // =======================================================
  // PARTICIPATION AVAILABILITY
  // =======================================================

  const canParticipate = useMemo(() => {
    if (!contest || error) {
      return false;
    }

    return canParticipateInContest(
      contest,
      now,
    );

  }, [contest, now, error]);

  // =======================================================
  // NOT FOUND
  // =======================================================

  const notFound =
    error?.isNotFound ?? false;

  // =======================================================
  // PUBLIC RESULT
  // =======================================================

  return {
    contest,

    loading,
    refreshing,
    error,

    notFound,

    displayStatus,
    canParticipate,

    refresh,
  };
}