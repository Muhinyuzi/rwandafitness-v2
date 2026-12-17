// features/contests/utils/contest.utils.ts

import {
  CONTEST_CURRENCY,
  CONTEST_DATE_FORMAT,
  CONTEST_DATETIME_FORMAT,
  CONTEST_TIMEZONE,
  DEFAULT_CONTEST_LANGUAGE,
  PUBLIC_CONTEST_STATUSES,
  type ContestDisplayStatus,
  type ContestFilter,
} from "../constants/contest.constants";

import type {
  Contest,
  ContestLanguage,
} from "../types/contest.types";

// =========================================================
// CONSTANTS
// =========================================================

const KINYARWANDA_MONTHS = [
  "Mutarama",
  "Gashyantare",
  "Werurwe",
  "Mata",
  "Gicurasi",
  "Kamena",
  "Nyakanga",
  "Kanama",
  "Nzeri",
  "Ukwakira",
  "Ugushyingo",
  "Ukuboza",
] as const;

const KINYARWANDA_DATE_FORMATTER =
  new Intl.DateTimeFormat("en-GB", {
    timeZone: CONTEST_TIMEZONE,
    calendar: "gregory",
    numberingSystem: "latn",
    day: "numeric",
    month: "numeric",
    year: "numeric",
  });

const KINYARWANDA_TIME_FORMATTER =
  new Intl.DateTimeFormat("en-GB", {
    timeZone: CONTEST_TIMEZONE,
    numberingSystem: "latn",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });

// =========================================================
// TYPES
// =========================================================

type ContestStatusData = Pick<
  Contest,
  "status" | "starts_at" | "ends_at" | "is_open"
>;

export interface ContestCountdownValue {
  days: number;
  hours: number;
  minutes: number;
  seconds: number;
  totalSeconds: number;
  isExpired: boolean;
}

// =========================================================
// DATE HELPERS
// =========================================================

export function parseContestDate(
  value: string | null | undefined,
): Date | null {
  if (!value) {
    return null;
  }

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? null
    : date;
}

// =========================================================
// KINYARWANDA DATE FORMATTING
// =========================================================

function formatKinyarwandaDate(
  date: Date,
): string | null {
  const parts =
    KINYARWANDA_DATE_FORMATTER.formatToParts(date);

  const day = parts.find(
    (part) => part.type === "day",
  )?.value;

  const month = parts.find(
    (part) => part.type === "month",
  )?.value;

  const year = parts.find(
    (part) => part.type === "year",
  )?.value;

  if (!day || !month || !year) {
    return null;
  }

  const monthIndex = Number(month) - 1;

  const monthName =
    KINYARWANDA_MONTHS[monthIndex];

  if (!monthName) {
    return null;
  }

  return `${day} ${monthName} ${year}`;
}

// =========================================================
// KINYARWANDA TIME FORMATTING
// =========================================================

function formatKinyarwandaTime(
  date: Date,
): string | null {
  const parts =
    KINYARWANDA_TIME_FORMATTER.formatToParts(date);

  const hour = parts.find(
    (part) => part.type === "hour",
  )?.value;

  const minute = parts.find(
    (part) => part.type === "minute",
  )?.value;

  if (!hour || !minute) {
    return null;
  }

  return `${hour}:${minute}`;
}

// =========================================================
// PUBLIC DATE FORMATTING
// =========================================================

export function formatContestDate(
  value: string | null | undefined,
  language: ContestLanguage = DEFAULT_CONTEST_LANGUAGE,
): string | null {
  const date = parseContestDate(value);

  if (!date) {
    return null;
  }

  if (language === "rw") {
    return formatKinyarwandaDate(date);
  }

  return new Intl.DateTimeFormat(
    language,
    CONTEST_DATE_FORMAT,
  ).format(date);
}

// =========================================================
// PUBLIC DATE AND TIME FORMATTING
// =========================================================

export function formatContestDateTime(
  value: string | null | undefined,
  language: ContestLanguage = DEFAULT_CONTEST_LANGUAGE,
): string | null {
  const date = parseContestDate(value);

  if (!date) {
    return null;
  }

  if (language === "rw") {
    const formattedDate =
      formatKinyarwandaDate(date);

    const formattedTime =
      formatKinyarwandaTime(date);

    if (!formattedDate || !formattedTime) {
      return null;
    }

    return `${formattedDate}, ${formattedTime}`;
  }

  return new Intl.DateTimeFormat(
    language,
    CONTEST_DATETIME_FORMAT,
  ).format(date);
}

// =========================================================
// DISPLAY STATUS
// =========================================================

export function getContestDisplayStatus(
  contest: ContestStatusData,
  now: number = Date.now(),
): ContestDisplayStatus {
  switch (contest.status) {
    case "draft":
      return "draft";

    case "canceled":
      return "canceled";

    case "completed":
      return "completed";

    case "closed":
      return "closed";

    case "published": {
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
        return "closed";
      }

      if (now >= endsAt.getTime()) {
        return "closed";
      }

      if (now < startsAt.getTime()) {
        return "upcoming";
      }

      return contest.is_open
        ? "open"
        : "closed";
    }

    default:
      return "closed";
  }
}

// =========================================================
// PUBLIC VISIBILITY
// =========================================================

export function isPublicContest(
  contest: Pick<Contest, "status">,
): boolean {
  return PUBLIC_CONTEST_STATUSES.includes(
    contest.status,
  );
}

// =========================================================
// PARTICIPATION AVAILABILITY
// =========================================================

export function canParticipateInContest(
  contest: ContestStatusData,
  now: number = Date.now(),
): boolean {
  return (
    contest.is_open &&
    getContestDisplayStatus(contest, now) === "open"
  );
}

// =========================================================
// CONTEST FILTERS
// =========================================================

export function matchesContestFilter(
  contest: Contest,
  filter: ContestFilter,
  now: number = Date.now(),
): boolean {
  if (!isPublicContest(contest)) {
    return false;
  }

  const status = getContestDisplayStatus(
    contest,
    now,
  );

  switch (filter) {
    case "current":
      return status === "open";

    case "upcoming":
      return status === "upcoming";

    case "past":
      return (
        status === "closed" ||
        status === "completed"
      );

    case "all":
      return true;

    default:
      return false;
  }
}

export function filterContests(
  contests: readonly Contest[],
  filter: ContestFilter,
  now: number = Date.now(),
): Contest[] {
  return contests.filter((contest) =>
    matchesContestFilter(
      contest,
      filter,
      now,
    ),
  );
}

// =========================================================
// FEATURED CONTESTS
// =========================================================

export function getFeaturedContests(
  contests: readonly Contest[],
): Contest[] {
  return contests.filter(
    (contest) =>
      isPublicContest(contest) &&
      contest.is_featured,
  );
}

// =========================================================
// NUMBER FORMATTING
// =========================================================

function parseNumericValue(
  value: string | number | null | undefined,
): number | null {
  if (
    value === null ||
    value === undefined
  ) {
    return null;
  }

  if (
    typeof value === "string" &&
    value.trim() === ""
  ) {
    return null;
  }

  const numericValue = Number(value);

  return Number.isFinite(numericValue)
    ? numericValue
    : null;
}

// =========================================================
// CURRENCY FORMATTING
// =========================================================

export function formatContestCurrency(
  value: string | number | null | undefined,
  language: ContestLanguage = DEFAULT_CONTEST_LANGUAGE,
): string | null {
  const amount = parseNumericValue(value);

  if (amount === null || amount < 0) {
    return null;
  }

  return new Intl.NumberFormat(language, {
    style: "currency",
    currency: CONTEST_CURRENCY,
    currencyDisplay: "code",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(amount);
}

// =========================================================
// PERCENTAGE FORMATTING
// =========================================================

export function formatContestPercentage(
  value: string | number | null | undefined,
  language: ContestLanguage = DEFAULT_CONTEST_LANGUAGE,
): string | null {
  const percentage = parseNumericValue(value);

  if (
    percentage === null ||
    percentage < 0 ||
    percentage > 100
  ) {
    return null;
  }

  return new Intl.NumberFormat(language, {
    style: "percent",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(percentage / 100);
}

// =========================================================
// COUNTDOWN
// =========================================================

export function getContestCountdown(
  targetDate: string | null | undefined,
  now: number = Date.now(),
): ContestCountdownValue | null {
  const target = parseContestDate(targetDate);

  if (!target) {
    return null;
  }

  const difference = target.getTime() - now;

  const totalSeconds = Math.max(
    0,
    Math.ceil(difference / 1000),
  );

  const days = Math.floor(
    totalSeconds / 86400,
  );

  const hours = Math.floor(
    (totalSeconds % 86400) / 3600,
  );

  const minutes = Math.floor(
    (totalSeconds % 3600) / 60,
  );

  const seconds = totalSeconds % 60;

  return {
    days,
    hours,
    minutes,
    seconds,
    totalSeconds,
    isExpired: difference <= 0,
  };
}