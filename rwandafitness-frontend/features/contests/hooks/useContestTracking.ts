// features/contests/hooks/useContestTracking.ts

"use client";

import {
  useEffect,
} from "react";

import {
  eventService,
} from "../services/event.service";

// =========================================================
// CONFIGURATION
// =========================================================

const VIEW_DEDUPLICATION_MS = 30_000;

// =========================================================
// TYPES
// =========================================================

export interface UseContestTrackingOptions {
  slug: string;
  enabled?: boolean;
}

interface TrackedView {
  trackedAt: number;
}

// =========================================================
// IN-MEMORY TRACKING
// =========================================================

const trackedViews = new Map<string, TrackedView>();

// =========================================================
// CLEANUP EXPIRED ENTRIES
// =========================================================

function cleanupExpiredViews(now: number): void {
  for (const [slug, entry] of trackedViews) {
    if (
      now - entry.trackedAt >=
      VIEW_DEDUPLICATION_MS
    ) {
      trackedViews.delete(slug);
    }
  }
}

// =========================================================
// TRACK CONTEST VIEW
// =========================================================

function trackContestView(slug: string): void {
  const normalizedSlug = slug.trim();

  if (!normalizedSlug) {
    return;
  }

  const now = Date.now();

  cleanupExpiredViews(now);

  // -------------------------------------------------------
  // PREVENT DUPLICATE TRACKING
  // -------------------------------------------------------

  if (trackedViews.has(normalizedSlug)) {
    return;
  }

  const entry: TrackedView = {
    trackedAt: now,
  };

  // Reserve the entry before sending the request.
  // This also prevents duplicate React Strict Mode effects.

  trackedViews.set(
    normalizedSlug,
    entry,
  );

  // -------------------------------------------------------
  // SEND MARKETING EVENT
  // -------------------------------------------------------

  void eventService
    .trackView(normalizedSlug)
    .then((result) => {
      if (
        result === null &&
        trackedViews.get(normalizedSlug) === entry
      ) {
        trackedViews.delete(normalizedSlug);
      }
    })
    .catch(() => {
      if (
        trackedViews.get(normalizedSlug) === entry
      ) {
        trackedViews.delete(normalizedSlug);
      }
    });
}

// =========================================================
// HOOK
// =========================================================

export function useContestTracking({
  slug,
  enabled = true,
}: UseContestTrackingOptions): void {

  useEffect(() => {
    if (!enabled) {
      return;
    }

    trackContestView(slug);

  }, [
    slug,
    enabled,
  ]);
}