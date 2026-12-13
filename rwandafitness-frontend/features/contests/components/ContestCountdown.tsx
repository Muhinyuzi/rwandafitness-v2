// features/contests/components/ContestCountdown.tsx

"use client";

import {
  useEffect,
  useRef,
  useState,
} from "react";

import {useTranslations} from "next-intl";

import {
  Clock,
  Timer,
} from "lucide-react";

import {
  COUNTDOWN_INTERVAL_MS,
} from "../constants/contest.constants";

import {
  getContestCountdown,
} from "../utils/contest.utils";

// =========================================================
// TYPES
// =========================================================

type CountdownMode =
  | "start"
  | "end"
  | "draw";

interface ContestCountdownProps {
  targetDate: string | null;
  mode?: CountdownMode;
  compact?: boolean;
  className?: string;
  onExpire?: () => void;
}

// =========================================================
// CONFIGURATION
// =========================================================

const COUNTDOWN_LABELS = {
  start: "startsIn",
  end: "endsIn",
  draw: "drawIn",
} as const;

// =========================================================
// HELPERS
// =========================================================

function padNumber(value: number): string {
  return String(value).padStart(2, "0");
}

// =========================================================
// COUNTDOWN UNIT
// =========================================================

interface CountdownUnitProps {
  value: number;
  label: string;
  compact: boolean;
}

function CountdownUnit({
  value,
  label,
  compact,
}: CountdownUnitProps) {
  return (
    <div
      className={[
        "flex min-w-0 flex-col items-center",
        "justify-center rounded-xl",
        "border border-[#007D36]/10",
        "bg-white",
        compact
          ? "px-1 py-2"
          : "px-2 py-4",
      ].join(" ")}
    >
      <span
        className={[
          "font-bold tabular-nums text-[#003D24]",
          compact
            ? "text-xl"
            : "text-2xl sm:text-3xl",
        ].join(" ")}
      >
        {padNumber(value)}
      </span>

      <span
        className={[
          "mt-1 text-center font-medium",
          "text-[#52665B]",
          compact
            ? "text-[10px]"
            : "text-xs",
        ].join(" ")}
      >
        {label}
      </span>
    </div>
  );
}

// =========================================================
// COMPONENT
// =========================================================

export default function ContestCountdown({
  targetDate,
  mode = "end",
  compact = false,
  className = "",
  onExpire,
}: ContestCountdownProps) {
  const t = useTranslations("Contests.countdown");

  const [now, setNow] = useState<number | null>(
    null,
  );

  const notifiedTargetRef =
    useRef<string | null>(null);

  const onExpireRef = useRef(onExpire);

  // -------------------------------------------------------
  // KEEP CALLBACK UPDATED
  // -------------------------------------------------------

  useEffect(() => {
    onExpireRef.current = onExpire;
  }, [onExpire]);

  // -------------------------------------------------------
  // COUNTDOWN TIMER
  // -------------------------------------------------------

  useEffect(() => {
    if (!targetDate) {
      return;
    }

    let intervalId: number | undefined;

    function tick() {
      const currentTime = Date.now();

      setNow(currentTime);

      const countdown = getContestCountdown(
        targetDate,
        currentTime,
      );

      if (!countdown || countdown.isExpired) {
        if (intervalId !== undefined) {
          window.clearInterval(intervalId);
          intervalId = undefined;
        }

        if (
          countdown?.isExpired &&
          notifiedTargetRef.current !== targetDate
        ) {
          notifiedTargetRef.current = targetDate;

          onExpireRef.current?.();
        }
      }
    }

    notifiedTargetRef.current = null;

    const initialCountdown = getContestCountdown(
      targetDate,
    );

    if (
      initialCountdown &&
      !initialCountdown.isExpired
    ) {
      intervalId = window.setInterval(
        tick,
        COUNTDOWN_INTERVAL_MS,
      );
    }

    tick();

    return () => {
      if (intervalId !== undefined) {
        window.clearInterval(intervalId);
      }
    };
  }, [targetDate]);

  // -------------------------------------------------------
  // COUNTDOWN VALUE
  // -------------------------------------------------------

  const countdown =
    now === null
      ? null
      : getContestCountdown(targetDate, now);

  if (!targetDate) {
    return null;
  }

  // -------------------------------------------------------
  // INITIAL RENDER
  // -------------------------------------------------------

  if (now === null) {
    return (
      <div
        aria-hidden="true"
        className={[
          "animate-pulse rounded-xl bg-[#F3FAF6]",
          compact ? "h-24" : "h-32",
          className,
        ].join(" ")}
      />
    );
  }

  if (!countdown) {
    return null;
  }

  // -------------------------------------------------------
  // EXPIRED STATE
  // -------------------------------------------------------

  if (countdown.isExpired) {
    if (mode !== "end") {
      return null;
    }

    return (
      <div
        className={[
          "flex items-center gap-2 rounded-xl",
          "border border-slate-200 bg-slate-50",
          "px-3 py-3 text-sm text-slate-600",
          className,
        ].join(" ")}
      >
        <Clock
          size={16}
          className="shrink-0"
          aria-hidden="true"
        />

        <span>{t("ended")}</span>
      </div>
    );
  }

  // -------------------------------------------------------
  // COUNTDOWN UNITS
  // -------------------------------------------------------

  const units = [
    {
      key: "days",
      value: countdown.days,
      label: t("days"),
    },
    {
      key: "hours",
      value: countdown.hours,
      label: t("hours"),
    },
    {
      key: "minutes",
      value: countdown.minutes,
      label: t("minutes"),
    },
    {
      key: "seconds",
      value: countdown.seconds,
      label: t("seconds"),
    },
  ];

  // -------------------------------------------------------
  // RENDER
  // -------------------------------------------------------

  return (
    <section
      className={[
        "rounded-2xl border",
        "border-[#007D36]/10 bg-[#F3FAF6]",
        compact ? "p-3" : "p-5",
        className,
      ].join(" ")}
    >
      <div
        className={[
          "mb-3 flex items-center gap-2",
          "font-semibold text-[#003D24]",
          compact ? "text-xs" : "text-sm",
        ].join(" ")}
      >
        <Timer
          size={compact ? 15 : 18}
          className="shrink-0 text-[#007D36]"
          aria-hidden="true"
        />

        <span>
          {t(COUNTDOWN_LABELS[mode])}
        </span>
      </div>

      <div
        role="timer"
        aria-live="off"
        className={[
          "grid grid-cols-4",
          compact ? "gap-1.5" : "gap-3",
        ].join(" ")}
      >
        {units.map((unit) => (
          <CountdownUnit
            key={unit.key}
            value={unit.value}
            label={unit.label}
            compact={compact}
          />
        ))}
      </div>
    </section>
  );
}