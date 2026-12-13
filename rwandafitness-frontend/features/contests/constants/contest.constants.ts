// features/contests/constants/contest.constants.ts

import type {
  ContestLanguage,
  ContestStatus,
} from "../types/contest.types";

// =========================================================
// DEFAULT LANGUAGE
// =========================================================

export const DEFAULT_CONTEST_LANGUAGE: ContestLanguage =
  "en";

// =========================================================
// CONTEST TIMEZONE
// =========================================================

export const CONTEST_TIMEZONE = "Africa/Kigali";

// =========================================================
// CONTEST CURRENCY
// =========================================================

export const CONTEST_CURRENCY = "RWF";

// =========================================================
// PUBLIC CONTEST STATUSES
// =========================================================

export const PUBLIC_CONTEST_STATUSES: readonly ContestStatus[] =
  [
    "published",
    "closed",
    "completed",
  ];

// =========================================================
// DISPLAY STATUSES
// =========================================================

export const CONTEST_DISPLAY_STATUSES = [
  "draft",
  "upcoming",
  "open",
  "closed",
  "completed",
  "canceled",
] as const;

export type ContestDisplayStatus =
  (typeof CONTEST_DISPLAY_STATUSES)[number];

// =========================================================
// LIST FILTERS
// =========================================================

export const CONTEST_FILTERS = [
  "all",
  "current",
  "upcoming",
  "past",
] as const;

export type ContestFilter =
  (typeof CONTEST_FILTERS)[number];

export const DEFAULT_CONTEST_FILTER: ContestFilter =
  "all";

// =========================================================
// COUNTDOWN
// =========================================================

export const COUNTDOWN_INTERVAL_MS = 1000;

// =========================================================
// DATE FORMATTING
// =========================================================

export const CONTEST_DATE_FORMAT: Intl.DateTimeFormatOptions =
  {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: CONTEST_TIMEZONE,
    calendar: "gregory",
    numberingSystem: "latn",
  };

export const CONTEST_DATETIME_FORMAT: Intl.DateTimeFormatOptions =
  {
    ...CONTEST_DATE_FORMAT,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  };