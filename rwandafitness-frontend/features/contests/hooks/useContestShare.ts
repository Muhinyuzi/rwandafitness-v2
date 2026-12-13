// features/contests/hooks/useContestShare.ts

"use client";

import {
  useCallback,
  useRef,
  useState,
} from "react";

import {
  eventService,
} from "../services/event.service";

// =========================================================
// TYPES
// =========================================================

export type ContestShareStatus =
  | "idle"
  | "sharing"
  | "shared"
  | "copied"
  | "canceled"
  | "error";

export interface UseContestShareOptions {
  slug: string;
  title: string;
  excerpt?: string;
}

export interface UseContestShareResult {
  status: ContestShareStatus;

  sharing: boolean;

  copied: boolean;

  shared: boolean;

  error: boolean;

  share: () => Promise<void>;

  reset: () => void;
}

// =========================================================
// SHARE URL
// =========================================================

function getContestShareUrl(): string {
  const url = new URL(window.location.href);

  // Remove query parameters and fragments.
  // Preserve the current locale and contest path.

  url.search = "";
  url.hash = "";

  return url.toString();
}

// =========================================================
// CLIPBOARD
// =========================================================

async function copyToClipboard(
  text: string,
): Promise<void> {
  if (
    !navigator.clipboard ||
    typeof navigator.clipboard.writeText !== "function"
  ) {
    throw new Error(
      "Clipboard is unavailable.",
    );
  }

  await navigator.clipboard.writeText(text);
}

// =========================================================
// ERROR HELPERS
// =========================================================

function isShareCanceled(
  error: unknown,
): boolean {
  return (
    error instanceof Error &&
    error.name === "AbortError"
  );
}

// =========================================================
// HOOK
// =========================================================

export function useContestShare({
  slug,
  title,
  excerpt,
}: UseContestShareOptions): UseContestShareResult {

  // =======================================================
  // STATE
  // =======================================================

  const [status, setStatus] =
    useState<ContestShareStatus>("idle");

  const sharingRef = useRef(false);

  // =======================================================
  // RESET
  // =======================================================

  const reset = useCallback(() => {
    if (!sharingRef.current) {
      setStatus("idle");
    }
  }, []);

  // =======================================================
  // SHARE CONTEST
  // =======================================================

  const share = useCallback(async () => {
    if (
      typeof window === "undefined" ||
      sharingRef.current
    ) {
      return;
    }

    const normalizedSlug = slug.trim();

    if (!normalizedSlug) {
      setStatus("error");
      return;
    }

    sharingRef.current = true;

    setStatus("sharing");

    try {

      // ---------------------------------------------------
      // PREPARE SHARE DATA
      // ---------------------------------------------------

      const url = getContestShareUrl();

      const shareData: ShareData = {
        title,
        url,
      };

      if (excerpt?.trim()) {
        shareData.text = excerpt.trim();
      }

      // ---------------------------------------------------
      // NATIVE SHARE
      // ---------------------------------------------------

      const supportsNativeShare =
        typeof navigator.share === "function" &&
        (
          typeof navigator.canShare !== "function" ||
          navigator.canShare(shareData)
        );

      if (supportsNativeShare) {
        try {
          await navigator.share(shareData);

          setStatus("shared");

          void eventService.trackShare(
            normalizedSlug,
          );

          return;

        } catch (shareError: unknown) {

          // User canceled the native share dialog.
          // Do not copy the URL or register an event.

          if (isShareCanceled(shareError)) {
            setStatus("canceled");
            return;
          }

          // Native sharing failed.
          // Attempt clipboard sharing instead.
        }
      }

      // ---------------------------------------------------
      // CLIPBOARD FALLBACK
      // ---------------------------------------------------

      await copyToClipboard(url);

      setStatus("copied");

      // ---------------------------------------------------
      // MARKETING EVENT
      // ---------------------------------------------------

      void eventService.trackShare(
        normalizedSlug,
      );

    } catch {

      setStatus("error");

    } finally {

      sharingRef.current = false;

    }

  }, [
    slug,
    title,
    excerpt,
  ]);

  // =======================================================
  // PUBLIC RESULT
  // =======================================================

  return {
    status,

    sharing: status === "sharing",

    copied: status === "copied",

    shared: status === "shared",

    error: status === "error",

    share,

    reset,
  };
}