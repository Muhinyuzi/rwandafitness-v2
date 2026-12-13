// features/contests/components/ContestDetailHero.tsx

"use client";

import {
  CalendarDays,
  ClipboardList,
  Gift,
  Share2,
  Sparkles,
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

import type {
  ContestDisplayStatus,
} from "../constants/contest.constants";

import {
  formatContestDateTime,
} from "../utils/contest.utils";

import ContestStatusBadge from "./ContestStatusBadge";
import ContestCountdown from "./ContestCountdown";
import ContestParticipationActions from "./ContestParticipationActions";

// =========================================================
// TYPES
// =========================================================

interface ContestDetailHeroProps {
  contest: ContestDetail;

  displayStatus: ContestDisplayStatus;

  canParticipate: boolean;

  onShare?: () => void;
}

// =========================================================
// COMPONENT
// =========================================================

export default function ContestDetailHero({
  contest,
  displayStatus,
  canParticipate,
  onShare,
}: ContestDetailHeroProps) {
  const t = useTranslations("Contests");

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  // =======================================================
  // CONTEST INFORMATION
  // =======================================================

  const startsAt = formatContestDateTime(
    contest.starts_at,
    language,
  );

  const endsAt = formatContestDateTime(
    contest.ends_at,
    language,
  );

  const showResultsStatus =
    displayStatus === "closed" ||
    displayStatus === "completed";

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <section
      aria-labelledby="contest-detail-title"
      className="min-w-0"
    >

      {/* =================================================
          HERO SURFACE
      ================================================= */}

      <div
        className={[
          "overflow-hidden rounded-3xl",
          "border border-[#007D36]/10",
          "bg-white shadow-sm",
        ].join(" ")}
      >

        <div
          className={[
            "grid min-w-0 items-start",
            "gap-5 p-4",
            "sm:gap-6 sm:p-6",
            "lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]",
            "lg:gap-8 lg:p-8",
          ].join(" ")}
        >

          {/* ===============================================
              COVER IMAGE
          =============================================== */}

          <div
            className={[
              "relative aspect-[4/3]",
              "w-full self-start",
              "overflow-hidden rounded-2xl",
              "bg-[#F3FAF6]",
            ].join(" ")}
          >
            {contest.cover_image ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={contest.cover_image}
                alt={contest.title}
                loading="eager"
                fetchPriority="high"
                decoding="async"
                className="h-full w-full object-cover"
              />
            ) : (
              <div
                className={[
                  "flex h-full w-full flex-col",
                  "items-center justify-center gap-4",
                  "bg-gradient-to-br",
                  "from-[#F3FAF6] to-[#C8EFDA]",
                ].join(" ")}
              >
                <div
                  className={[
                    "flex h-24 w-24",
                    "sm:h-28 sm:w-28",
                    "items-center justify-center",
                    "rounded-full bg-white/80",
                    "shadow-sm",
                  ].join(" ")}
                >
                  <Trophy
                    size={64}
                    strokeWidth={1.5}
                    className="text-[#007D36]"
                    aria-hidden="true"
                  />
                </div>

                <span className="font-bold text-[#003D24]">
                  {t("header.badge")}
                </span>

                <span className="sr-only">
                  {t("states.noImage")}
                </span>
              </div>
            )}
          </div>

          {/* ===============================================
              CONTEST CONTENT
          =============================================== */}

          <div className="min-w-0">

            {/* STATUS AND FEATURED BADGES */}

            <div className="flex flex-wrap items-center gap-2">

              <ContestStatusBadge
                status={displayStatus}
              />

              {contest.is_featured && (
                <span
                  className={[
                    "inline-flex items-center gap-1.5",
                    "rounded-full bg-[#FFD21A]/25",
                    "px-3 py-1.5",
                    "text-xs font-bold text-[#785800]",
                  ].join(" ")}
                >
                  <Sparkles
                    size={14}
                    aria-hidden="true"
                  />

                  {t("card.featured")}
                </span>
              )}

            </div>

            {/* CONTEST TYPE */}

            <div
              className={[
                "mt-3 inline-flex items-center gap-2",
                "text-sm font-semibold text-[#007D36]",
              ].join(" ")}
            >
              <ClipboardList
                size={17}
                aria-hidden="true"
              />

              {t("card.quiz")}
            </div>

            {/* TITLE */}

            <h1
              id="contest-detail-title"
              className={[
                "mt-3 break-words",
                "text-2xl font-extrabold",
                "leading-tight tracking-tight",
                "text-[#003D24]",
                "sm:text-3xl lg:text-4xl",
              ].join(" ")}
            >
              {contest.title}
            </h1>

            <div
              aria-hidden="true"
              className={[
                "mt-3 h-1 w-16",
                "rounded-full bg-[#FFD21A]",
              ].join(" ")}
            />

            {/* EXCERPT */}

            {contest.excerpt && (
              <p
                className={[
                  "mt-3 text-sm sm:text-base",
                  "leading-relaxed text-[#52665B]",
                ].join(" ")}
              >
                {contest.excerpt}
              </p>
            )}

            {/* =============================================
                QUESTIONS AND PRIZES
            ============================================= */}

            <div
              className={[
                "mt-4 grid grid-cols-2 gap-3",
                "rounded-xl bg-[#F3FAF6] p-3",
                "sm:p-4",
              ].join(" ")}
            >

              <div className="flex min-w-0 items-center gap-2">
                <ClipboardList
                  size={22}
                  className="shrink-0 text-[#007D36]"
                  aria-hidden="true"
                />

                <span className="text-sm font-semibold text-[#003D24]">
                  {t("card.questions", {
                    count: contest.questions_count,
                  })}
                </span>
              </div>

              <div className="flex min-w-0 items-center gap-2">
                <Gift
                  size={22}
                  className="shrink-0 text-[#007D36]"
                  aria-hidden="true"
                />

                <span className="text-sm font-semibold text-[#003D24]">
                  {t("card.prizes", {
                    count: contest.prizes_count,
                  })}
                </span>
              </div>

            </div>

            {/* =============================================
                CONTEST DATES
            ============================================= */}

            <div className="mt-4 space-y-2">

              {startsAt && (
                <div className="flex items-start gap-2">
                  <CalendarDays
                    size={17}
                    className="mt-0.5 shrink-0 text-[#007D36]"
                    aria-hidden="true"
                  />

                  <span className="text-sm text-[#52665B]">
                    {t("card.startsAt", {
                      date: startsAt,
                    })}
                  </span>
                </div>
              )}

              {endsAt && (
                <div className="flex items-start gap-2">
                  <CalendarDays
                    size={17}
                    className="mt-0.5 shrink-0 text-[#007D36]"
                    aria-hidden="true"
                  />

                  <span className="text-sm text-[#52665B]">
                    {t("card.endsAt", {
                      date: endsAt,
                    })}
                  </span>
                </div>
              )}

            </div>

            {/* =============================================
                COUNTDOWN
            ============================================= */}

            {displayStatus === "upcoming" && (
              <ContestCountdown
                targetDate={contest.starts_at}
                mode="start"
                className="mt-4"
              />
            )}

            {displayStatus === "open" && (
              <ContestCountdown
                targetDate={contest.ends_at}
                mode="end"
                className="mt-4"
              />
            )}

            {/* =============================================
                RESULTS STATUS
            ============================================= */}

            {showResultsStatus && (
              <div
                className={[
                  "mt-4 flex items-center gap-3",
                  "rounded-xl p-4",
                  "text-sm font-semibold",
                  contest.results_are_finalized
                    ? "bg-[#F3FAF6] text-[#007D36]"
                    : "bg-[#FFD21A]/15 text-[#785800]",
                ].join(" ")}
              >
                <Trophy
                  size={21}
                  className="shrink-0"
                  aria-hidden="true"
                />

                {contest.results_are_finalized
                  ? t("statuses.resultsFinalized")
                  : t("statuses.resultsPending")}
              </div>
            )}

            {/* =============================================
                PARTICIPATION ACTIONS
            ============================================= */}

            <div
              className={[
                "mt-5 border-t",
                "border-[#007D36]/10",
                "pt-4",
              ].join(" ")}
            >
              <ContestParticipationActions
                key={[
                  contest.slug,
                  contest.status,
                  displayStatus,
                  contest.results_are_finalized,
                ].join(":")}
                contest={contest}
                displayStatus={displayStatus}
                canParticipate={canParticipate}
              />
            </div>

            {/* =============================================
                SHARE ACTION
            ============================================= */}

            {onShare && (
              <button
                type="button"
                onClick={onShare}
                className={[
                  "mt-3 inline-flex w-full",
                  "items-center justify-center gap-2",
                  "rounded-xl border",
                  "border-[#007D36]/20",
                  "bg-white px-5 py-3",
                  "text-sm font-semibold",
                  "text-[#007D36]",
                  "transition-colors",
                  "hover:bg-[#F3FAF6]",
                  "focus-visible:outline-2",
                  "focus-visible:outline-offset-2",
                  "focus-visible:outline-[#007D36]",
                ].join(" ")}
              >
                <Share2
                  size={18}
                  aria-hidden="true"
                />

                {t("actions.share")}
              </button>
            )}

          </div>

        </div>

        {/* ===============================================
            BRAND STRIPE
        =============================================== */}

        <div
          aria-hidden="true"
          className="flex h-1 w-full"
        >
          <div className="flex-1 bg-[#007D36]" />
          <div className="flex-1 bg-[#FFD21A]" />
          <div className="flex-1 bg-[#00CFFF]" />
        </div>

      </div>

    </section>
  );
}