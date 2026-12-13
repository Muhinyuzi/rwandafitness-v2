// features/contests/services/event.service.ts

import {
  apiClient,
  getAuthToken,
  ApiError,
} from "@/lib/api-client";

import type {
  ContestEventPayload,
  ContestEventResult,
} from "../types/event.types";

// =========================================================
// CONFIGURATION
// =========================================================

const BASE_PATH = "/api/contests/";

const VISITOR_STORAGE_KEY = "rf_contest_visitor_id";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// =========================================================
// VISITOR IDENTITY
// =========================================================

let memoryVisitorId: string | null = null;

function createVisitorId(): string {
  return crypto.randomUUID();
}

export function getContestVisitorId(): string {
  if (typeof window === "undefined") {
    throw new Error(
      "Visitor identity is only available in the browser.",
    );
  }

  if (memoryVisitorId) {
    return memoryVisitorId;
  }

  try {
    const existingId = localStorage.getItem(
      VISITOR_STORAGE_KEY,
    );

    if (
      existingId &&
      UUID_PATTERN.test(existingId)
    ) {
      memoryVisitorId = existingId;

      return existingId;
    }
  } catch {
    // Storage may be unavailable.
  }

  const visitorId = createVisitorId();

  memoryVisitorId = visitorId;

  try {
    localStorage.setItem(
      VISITOR_STORAGE_KEY,
      visitorId,
    );
  } catch {
    // Keep the visitor identity in memory.
  }

  return visitorId;
}

// =========================================================
// REQUEST OPTIONS
// =========================================================

export interface EventRequestOptions {
  signal?: AbortSignal;
}

// =========================================================
// REGISTER EVENT
// =========================================================

async function registerEvent(
  slug: string,
  payload: ContestEventPayload,
  options: EventRequestOptions = {},
): Promise<ContestEventResult> {
  const token = getAuthToken();

  const encodedSlug = encodeURIComponent(slug);

  const endpoint =
    `${BASE_PATH}${encodedSlug}/events/`;

  const {
    visitor_id: _visitorId,
    ...eventData
  } = payload;

  const requestPayload = token
    ? eventData
    : {
        ...eventData,
        visitor_id: getContestVisitorId(),
      };

  try {
    return await apiClient.post<ContestEventResult>(
      endpoint,
      requestPayload,
      {
        auth: token ? "required" : "none",
        token,
        signal: options.signal,
      },
    );
  } catch (error) {
    // An invalid token must not prevent anonymous tracking.
    // Only retry after an explicit authentication rejection.

    if (
      token &&
      error instanceof ApiError &&
      error.isUnauthorized &&
      !options.signal?.aborted
    ) {
      return apiClient.post<ContestEventResult>(
        endpoint,
        {
          ...eventData,
          visitor_id: getContestVisitorId(),
        },
        {
          auth: "none",
          signal: options.signal,
        },
      );
    }

    throw error;
  }
}

// =========================================================
// SAFE MARKETING TRACKING
// =========================================================

async function trackSafely(
  slug: string,
  payload: ContestEventPayload,
  options: EventRequestOptions = {},
): Promise<ContestEventResult | null> {
  try {
    return await registerEvent(
      slug,
      payload,
      options,
    );
  } catch {
    // Marketing failures must never interrupt
    // the user's contest experience.

    return null;
  }
}

// =========================================================
// EVENT SERVICE
// =========================================================

export const eventService = {
  // -------------------------------------------------------
  // REGISTER EVENT
  // -------------------------------------------------------

  register(
    slug: string,
    payload: ContestEventPayload,
    options: EventRequestOptions = {},
  ): Promise<ContestEventResult> {
    return registerEvent(
      slug,
      payload,
      options,
    );
  },

  // -------------------------------------------------------
  // TRACK CONTEST VIEW
  // -------------------------------------------------------

  trackView(
    slug: string,
    options: EventRequestOptions = {},
  ): Promise<ContestEventResult | null> {
    return trackSafely(
      slug,
      {
        event_type: "view",
      },
      options,
    );
  },

  // -------------------------------------------------------
  // TRACK QUIZ START
  // -------------------------------------------------------

  trackStart(
    slug: string,
    options: EventRequestOptions = {},
  ): Promise<ContestEventResult | null> {
    return trackSafely(
      slug,
      {
        event_type: "start",
      },
      options,
    );
  },

  // -------------------------------------------------------
  // TRACK CONTEST SHARE
  // -------------------------------------------------------

  trackShare(
    slug: string,
    options: EventRequestOptions = {},
  ): Promise<ContestEventResult | null> {
    return trackSafely(
      slug,
      {
        event_type: "share",
      },
      options,
    );
  },

  // -------------------------------------------------------
  // TRACK SPONSOR CLICK
  // -------------------------------------------------------

  trackSponsorClick(
    slug: string,
    sponsorId: number,
    options: EventRequestOptions = {},
  ): Promise<ContestEventResult | null> {
    return trackSafely(
      slug,
      {
        event_type: "sponsor_click",
        sponsor_id: sponsorId,
      },
      options,
    );
  },
};