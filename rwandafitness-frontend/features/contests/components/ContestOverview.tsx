// features/contests/components/ContestOverview.tsx

"use client";

import {
  BookOpen,
  CalendarDays,
  CalendarClock,
  ClipboardList,
  Info,
  ListChecks,
  Send,
  Target,
  Trophy,
} from "lucide-react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import type {
  ContestDetail,
  ContestLanguage,
} from "../types/contest.types";

import {
  formatContestDateTime,
  formatContestPercentage,
} from "../utils/contest.utils";

// =========================================================
// TYPES
// =========================================================

interface ContestOverviewProps {
  contest: ContestDetail;
}

// =========================================================
// COMPONENT
// =========================================================

export default function ContestOverview({
  contest,
}: ContestOverviewProps) {
  const t = useTranslations("Contests");

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  // =======================================================
  // FORMAT CONTEST DATES
  // =======================================================

  const startsAt = formatContestDateTime(
    contest.starts_at,
    language,
  );

  const endsAt = formatContestDateTime(
    contest.ends_at,
    language,
  );

  const drawAt = formatContestDateTime(
    contest.draw_at,
    language,
  );

  // =======================================================
  // FORMAT SCORES
  // =======================================================

  const minimumScore = formatContestPercentage(
    contest.minimum_score_percentage,
    language,
  );

  const minimumScoreValue = Number(
    contest.minimum_score_percentage,
  );

  const hasValidMinimumScore =
    minimumScore !== null &&
    Number.isFinite(minimumScoreValue) &&
    minimumScoreValue >= 0 &&
    minimumScoreValue <= 100;

  const numberFormatter =
    new Intl.NumberFormat(language);

  // =======================================================
  // CONTEST INFORMATION
  // =======================================================

  const information = [
    {
      key: "starts-at",
      icon: CalendarDays,
      label: t("detail.startsAt"),
      value:
        startsAt ?? t("states.unavailable"),
    },
    {
      key: "ends-at",
      icon: CalendarClock,
      label: t("detail.endsAt"),
      value:
        endsAt ?? t("states.unavailable"),
    },
    {
      key: "draw-at",
      icon: Trophy,
      label: t("detail.drawAt"),
      value:
        drawAt ?? t("detail.drawDatePending"),
    },
    {
      key: "questions-count",
      icon: ClipboardList,
      label: t("detail.questionsCount"),
      value: numberFormatter.format(
        contest.questions_count,
      ),
    },
    {
      key: "maximum-score",
      icon: Target,
      label: t("detail.maximumScore"),
      value: numberFormatter.format(
        contest.maximum_score,
      ),
    },
  ];

  // =======================================================
  // PARTICIPATION STEPS
  // =======================================================

  const steps = [
    {
      number: 1,
      icon: BookOpen,
      description: t("detail.stepOne"),
      background: "bg-[#E1F5E8]",
      color: "text-[#007D36]",
    },
    {
      number: 2,
      icon: ClipboardList,
      description: t("detail.stepTwo"),
      background: "bg-[#00CFFF]/10",
      color: "text-[#007E9B]",
    },
    {
      number: 3,
      icon: Send,
      description: t("detail.stepThree"),
      background: "bg-[#E1F5E8]",
      color: "text-[#007D36]",
    },
    {
      number: 4,
      icon: Trophy,
      description: t("detail.stepFour"),
      background: "bg-[#FFD21A]/20",
      color: "text-[#947000]",
    },
  ];

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <div
      className={[
        "grid min-w-0 items-start gap-6",
        "lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]",
      ].join(" ")}
    >

      {/* =================================================
          LEFT COLUMN
      ================================================= */}

      <div className="min-w-0 space-y-6">

        {/* ===============================================
            ABOUT THIS CONTEST
        =============================================== */}

        <section
          aria-labelledby="contest-overview-title"
          className={[
            "rounded-2xl border",
            "border-[#007D36]/10",
            "bg-white p-5 shadow-sm",
            "sm:p-7",
          ].join(" ")}
        >

          <div className="flex items-center gap-3">

            <div
              className={[
                "flex h-11 w-11 shrink-0",
                "items-center justify-center",
                "rounded-xl bg-[#E1F5E8]",
                "text-[#007D36]",
              ].join(" ")}
            >
              <Info
                size={23}
                aria-hidden="true"
              />
            </div>

            <h2
              id="contest-overview-title"
              className={[
                "text-xl font-extrabold",
                "tracking-tight text-[#003D24]",
                "sm:text-2xl",
              ].join(" ")}
            >
              {t("detail.overview")}
            </h2>

          </div>

          <div
            aria-hidden="true"
            className={[
              "mt-4 h-1 w-14",
              "rounded-full bg-[#FFD21A]",
            ].join(" ")}
          />

          {contest.description.trim() ? (
            <div
              className={[
                "mt-5 whitespace-pre-wrap",
                "break-words text-base",
                "leading-relaxed text-[#52665B]",
              ].join(" ")}
            >
              {contest.description}
            </div>
          ) : contest.excerpt.trim() ? (
            <p
              className={[
                "mt-5 break-words",
                "text-base leading-relaxed",
                "text-[#52665B]",
              ].join(" ")}
            >
              {contest.excerpt}
            </p>
          ) : (
            <p className="mt-5 text-sm text-[#52665B]">
              {t("states.unavailable")}
            </p>
          )}

        </section>

        {/* ===============================================
            HOW IT WORKS
        =============================================== */}

        <section
          aria-labelledby="contest-how-it-works-title"
          className={[
            "rounded-2xl border",
            "border-[#007D36]/10",
            "bg-white p-5 shadow-sm",
            "sm:p-7",
          ].join(" ")}
        >

          <div className="flex items-center gap-3">

            <div
              className={[
                "flex h-11 w-11 shrink-0",
                "items-center justify-center",
                "rounded-xl bg-[#FFD21A]/20",
                "text-[#947000]",
              ].join(" ")}
            >
              <ListChecks
                size={23}
                aria-hidden="true"
              />
            </div>

            <h2
              id="contest-how-it-works-title"
              className={[
                "text-xl font-extrabold",
                "tracking-tight text-[#003D24]",
                "sm:text-2xl",
              ].join(" ")}
            >
              {t("detail.howItWorks")}
            </h2>

          </div>

          <ol className="mt-6 space-y-3">

            {steps.map((step) => {
              const Icon = step.icon;

              return (
                <li
                  key={step.number}
                  className={[
                    "flex items-center gap-4",
                    "rounded-xl border",
                    "border-[#007D36]/5",
                    "bg-[#F3FAF6] p-4",
                    "transition-colors",
                    "hover:border-[#007D36]/15",
                  ].join(" ")}
                >

                  <div
                    className={[
                      "flex h-12 w-12 shrink-0",
                      "items-center justify-center",
                      "rounded-xl",
                      step.background,
                      step.color,
                    ].join(" ")}
                  >
                    <Icon
                      size={24}
                      strokeWidth={1.8}
                      aria-hidden="true"
                    />
                  </div>

                  <div className="min-w-0 flex-1">

                    <span
                      aria-hidden="true"
                      className={[
                        "text-xs font-extrabold",
                        "tracking-wider",
                        "text-[#007D36]",
                      ].join(" ")}
                    >
                      {String(step.number).padStart(
                        2,
                        "0",
                      )}
                    </span>

                    <p
                      className={[
                        "mt-1 text-sm font-medium",
                        "leading-relaxed",
                        "text-[#003D24]",
                        "sm:text-base",
                      ].join(" ")}
                    >
                      {step.description}
                    </p>

                  </div>

                </li>
              );
            })}

          </ol>

        </section>

      </div>

      {/* =================================================
          RIGHT COLUMN — CONTEST INFORMATION
      ================================================= */}

      <section
        aria-labelledby="contest-information-title"
        className={[
          "min-w-0 rounded-2xl border",
          "border-[#007D36]/10",
          "bg-white p-5 shadow-sm",
          "sm:p-6",
        ].join(" ")}
      >

        <div className="flex items-center gap-3">

          <div
            className={[
              "flex h-11 w-11 shrink-0",
              "items-center justify-center",
              "rounded-xl bg-[#E1F5E8]",
              "text-[#007D36]",
            ].join(" ")}
          >
            <CalendarDays
              size={23}
              aria-hidden="true"
            />
          </div>

          <h2
            id="contest-information-title"
            className={[
              "text-lg font-extrabold",
              "tracking-tight text-[#003D24]",
              "sm:text-xl",
            ].join(" ")}
          >
            {t("detail.information")}
          </h2>

        </div>

        {/* ===============================================
            IMPORTANT INFORMATION
        =============================================== */}

        <dl className="mt-5">

          {information.map((item) => {
            const Icon = item.icon;

            return (
              <div
                key={item.key}
                className={[
                  "flex items-start gap-3",
                  "border-b border-[#007D36]/10",
                  "py-4",
                ].join(" ")}
              >

                <Icon
                  size={19}
                  className={[
                    "mt-0.5 shrink-0",
                    "text-[#007D36]",
                  ].join(" ")}
                  aria-hidden="true"
                />

                <div className="min-w-0">

                  <dt className="text-xs text-[#52665B]">
                    {item.label}
                  </dt>

                  <dd
                    className={[
                      "mt-1 break-words",
                      "text-sm font-semibold",
                      "text-[#003D24]",
                    ].join(" ")}
                  >
                    {item.value}
                  </dd>

                </div>

              </div>
            );
          })}

        </dl>

        {/* ===============================================
            TIMEZONE
        =============================================== */}

        <p className="mt-3 text-xs text-[#52665B]">
          {t("detail.timezone")}
        </p>

        {/* ===============================================
            MINIMUM QUALIFYING SCORE
        =============================================== */}

        <div
          className={[
            "mt-5 rounded-xl border",
            "border-[#007D36]/10",
            "bg-gradient-to-br",
            "from-[#F3FAF6] to-[#E1F5E8]",
            "p-5",
          ].join(" ")}
        >

          <div className="flex items-center gap-2">

            <Target
              size={19}
              className="shrink-0 text-[#007D36]"
              aria-hidden="true"
            />

            <h3 className="text-sm font-bold text-[#007D36]">
              {t("detail.minimumScore")}
            </h3>

          </div>

          {hasValidMinimumScore ? (
            <>

              <p
                className={[
                  "mt-3 text-4xl font-extrabold",
                  "tracking-tight text-[#003D24]",
                  "tabular-nums",
                ].join(" ")}
              >
                {minimumScore}
              </p>

              <div
                role="meter"
                aria-label={t("detail.minimumScore")}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={minimumScoreValue}
                aria-valuetext={minimumScore ?? undefined}
                className={[
                  "mt-4 h-2.5 w-full",
                  "overflow-hidden rounded-full",
                  "bg-[#C8EFDA]",
                ].join(" ")}
              >
                <div
                  className={[
                    "h-full rounded-full",
                    "bg-[#007D36]",
                  ].join(" ")}
                  style={{
                    width: `${minimumScoreValue}%`,
                  }}
                />
              </div>

              <p
                className={[
                  "mt-3 text-xs leading-relaxed",
                  "text-[#52665B]",
                ].join(" ")}
              >
                {t("detail.minimumScoreDescription")}
              </p>

            </>
          ) : (
            <p className="mt-3 text-sm text-[#52665B]">
              {t("states.unavailable")}
            </p>
          )}

        </div>

      </section>

    </div>
  );
}