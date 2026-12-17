// features/contests/components/ParticipationCard.tsx

"use client";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Clock,
  Gift,
  Trophy,
} from "lucide-react";

import {Link} from "@/i18n/navigation";

import type {
  ContestLanguage,
} from "../types/contest.types";

import type {
  MyParticipation,
} from "../types/participation.types";

import {
  formatContestDate,
} from "../utils/contest.utils";

import {
  canViewParticipationContest,
  canViewParticipationResults,
  getParticipationDisplayStatus,
  getParticipationEligibility,
  getParticipationScore,
  getParticipationStatusTone,
  getParticipationWinner,
  hasFinalizedParticipationResults,
  hasParticipationPrizeDelivered,
  type ParticipationStatusTone,
} from "../utils/participation.utils";


// =========================================================
// TYPES
// =========================================================

interface ParticipationCardProps {
  participation: MyParticipation;
  className?: string;
  showResultsLink?: boolean;
}


// =========================================================
// STATUS STYLES
// =========================================================

const STATUS_STYLES: Record<
  ParticipationStatusTone,
  string
> = {
  neutral:
    "bg-slate-100 text-slate-700",

  info:
    "bg-sky-50 text-sky-800",

  success:
    "bg-[#F3FAF6] text-[#007D36]",

  warning:
    "bg-[#FFD21A]/20 text-[#785800]",

  danger:
    "bg-red-50 text-red-700",
};


// =========================================================
// COMPONENT
// =========================================================

export default function ParticipationCard({
  participation,
  className = "",
  showResultsLink = false,
}: ParticipationCardProps) {

  const t = useTranslations(
    "Contests.myParticipations",
  );

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";


  // =======================================================
  // PARTICIPATION INFORMATION
  // =======================================================

  const status =
    getParticipationDisplayStatus(participation);

  const tone =
    getParticipationStatusTone(status);

  const eligibility =
    getParticipationEligibility(participation);

  const score =
    getParticipationScore(participation);

  const winner =
    getParticipationWinner(participation);

  const prizeDelivered =
    hasParticipationPrizeDelivered(participation);

  const resultsFinalized =
    hasFinalizedParticipationResults(participation);

  const canViewContest =
    canViewParticipationContest(participation);

  const canViewResults =
    showResultsLink &&
    canViewParticipationResults(participation);


  // =======================================================
  // DATES
  // =======================================================

  const submittedAt = formatContestDate(
    participation.submitted_at,
    language,
  );

  const endsAt = formatContestDate(
    participation.ends_at,
    language,
  );

  const deliveredAt =
    prizeDelivered && winner?.delivered_at
      ? formatContestDate(
          winner.delivered_at,
          language,
        )
      : null;


  // =======================================================
  // NAVIGATION
  // =======================================================

  const contestHref =
    `/contests/${encodeURIComponent(
      participation.contest_slug,
    )}`;

  const resultsHref =
    `${contestHref}/results`;


  // =======================================================
  // SCORE FORMATTING
  // =======================================================

  const percentageLabel =
    score?.percentage !== null &&
    score?.percentage !== undefined
      ? new Intl.NumberFormat(language, {
          style: "percent",
          maximumFractionDigits: 2,
        }).format(score.percentage / 100)
      : null;


  // =======================================================
  // COVER CONTENT
  // =======================================================

  const coverContent =
    participation.contest_cover_image ? (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={participation.contest_cover_image}
        alt={participation.contest_title}
        loading="lazy"
        decoding="async"
        className={[
          "h-full w-full object-cover",
          "transition-transform duration-500",
          "group-hover:scale-105",
        ].join(" ")}
      />
    ) : (
      <div
        className={[
          "flex h-full w-full flex-col",
          "items-center justify-center gap-3",
          "bg-gradient-to-br",
          "from-[#003D24] to-[#007D36]",
          "text-white",
        ].join(" ")}
      >
        <Trophy
          size={48}
          strokeWidth={1.4}
          className="text-[#FFD21A]"
          aria-hidden="true"
        />

        <span className="text-sm font-semibold">
          RwandaFitness Contests
        </span>
      </div>
    );


  // =======================================================
  // RENDER
  // =======================================================

  return (
    <article
      className={[
        "group flex h-full min-w-0 flex-col",
        "overflow-hidden rounded-2xl",
        "border border-[#007D36]/10 bg-white",
        "shadow-sm transition-shadow duration-300",
        "hover:shadow-lg",
        className,
      ].join(" ")}
    >

      {/* =================================================
          COVER IMAGE
      ================================================= */}

      <div
        className={[
          "relative aspect-[16/10]",
          "overflow-hidden bg-[#F3FAF6]",
        ].join(" ")}
      >

        {canViewContest ? (
          <Link
            href={contestHref}
            aria-label={participation.contest_title}
            className={[
              "block h-full w-full",
              "focus-visible:outline-2",
              "focus-visible:outline-offset-[-4px]",
              "focus-visible:outline-[#FFD21A]",
            ].join(" ")}
          >
            {coverContent}
          </Link>
        ) : (
          coverContent
        )}

        {/* CONTEST STATUS */}

        <div className="absolute left-3 top-3 max-w-[calc(100%-1.5rem)]">
          <span
            className={[
              "inline-flex rounded-full",
              "bg-white px-3 py-1.5",
              "text-xs font-bold text-[#003D24]",
              "shadow-sm",
            ].join(" ")}
          >
            {t(
              `contestStatuses.${participation.contest_status}`,
            )}
          </span>
        </div>

        {/* WINNER BADGE */}

        {winner && (
          <div
            className={[
              "absolute bottom-3 left-3",
              "inline-flex items-center gap-1.5",
              "rounded-full bg-[#FFD21A]",
              "px-3 py-1.5",
              "text-xs font-bold text-[#003D24]",
              "shadow-sm",
            ].join(" ")}
          >
            <Trophy
              size={15}
              aria-hidden="true"
            />

            {t("statuses.winner")}
          </div>
        )}

      </div>


      {/* =================================================
          CARD CONTENT
      ================================================= */}

      <div className="flex flex-1 flex-col p-4 sm:p-5">

        {/* PARTICIPATION REFERENCE */}

        <div
          className={[
            "mb-3 inline-flex w-fit",
            "items-center gap-1.5",
            "rounded-full bg-[#F3FAF6]",
            "px-3 py-1",
            "text-xs font-semibold text-[#007D36]",
          ].join(" ")}
        >
          <ClipboardList
            size={14}
            aria-hidden="true"
          />

          {t("card.reference", {
            id: participation.id,
          })}
        </div>


        {/* TITLE */}

        <h3
          className={[
            "break-words text-xl",
            "font-bold leading-snug",
            "text-[#003D24]",
          ].join(" ")}
        >
          {canViewContest ? (
            <Link
              href={contestHref}
              className={[
                "transition-colors",
                "hover:text-[#007D36]",
                "focus-visible:outline-2",
                "focus-visible:outline-offset-4",
                "focus-visible:outline-[#007D36]",
              ].join(" ")}
            >
              {participation.contest_title}
            </Link>
          ) : (
            participation.contest_title
          )}
        </h3>


        {/* PERSONAL STATUS */}

        <div className="mt-3">
          <span
            className={[
              "inline-flex max-w-full",
              "items-center gap-1.5",
              "rounded-full px-3 py-1.5",
              "text-xs font-semibold",
              STATUS_STYLES[tone],
            ].join(" ")}
          >
            {tone === "success" ? (
              <CheckCircle2
                size={15}
                className="shrink-0"
                aria-hidden="true"
              />
            ) : tone === "info" ? (
              <Clock
                size={15}
                className="shrink-0"
                aria-hidden="true"
              />
            ) : null}

            {t(`statuses.${status}`)}
          </span>
        </div>


        {/* =================================================
            DATES
        ================================================= */}

        <div className="mt-4 space-y-2">

          {submittedAt && (
            <div className="flex items-start gap-2">
              <CalendarDays
                size={16}
                className="shrink-0 text-[#007D36]"
                aria-hidden="true"
              />

              <span className="text-xs text-[#52665B]">
                {t("card.submittedAt", {
                  date: submittedAt,
                })}
              </span>
            </div>
          )}

          {endsAt && (
            <div className="flex items-start gap-2">
              <CalendarDays
                size={16}
                className="shrink-0 text-[#007D36]"
                aria-hidden="true"
              />

              <span className="text-xs text-[#52665B]">
                {t("card.endsAt", {
                  date: endsAt,
                })}
              </span>
            </div>
          )}

        </div>


        {/* =================================================
            SCORE
        ================================================= */}

        {score !== null && (
          <div
            className={[
              "mt-5 rounded-xl",
              "bg-[#F3FAF6] p-4",
            ].join(" ")}
          >

            <div className="grid grid-cols-2 gap-3">

              <div className="min-w-0">

                <p className="text-xs text-[#52665B]">
                  {t("card.score")}
                </p>

                <p
                  className={[
                    "mt-1 break-words text-2xl",
                    "font-bold text-[#003D24]",
                  ].join(" ")}
                >
                  {score.score}/{score.maximumScore}
                </p>

              </div>

              {percentageLabel !== null && (
                <div className="min-w-0 text-right">

                  <p className="text-xs text-[#52665B]">
                    {t("card.percentage")}
                  </p>

                  <p
                    className={[
                      "mt-1 break-words text-2xl",
                      "font-bold text-[#007D36]",
                    ].join(" ")}
                  >
                    {percentageLabel}
                  </p>

                </div>
              )}

            </div>

            {score.percentage !== null && (
              <div
                role="progressbar"
                aria-label={t("card.percentage")}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={score.percentage}
                className={[
                  "mt-3 h-2 overflow-hidden",
                  "rounded-full bg-[#007D36]/10",
                ].join(" ")}
              >
                <div
                  className={[
                    "h-full rounded-full",
                    "bg-[#007D36]",
                  ].join(" ")}
                  style={{
                    width: `${score.percentage}%`,
                  }}
                />
              </div>
            )}

          </div>
        )}


        {/* =================================================
            ELIGIBILITY
        ================================================= */}

        {eligibility !== "unavailable" && (
          <div
            className={[
              "mt-4 flex items-center gap-2",
              "text-xs font-semibold",
              eligibility === "eligible"
                ? "text-[#007D36]"
                : eligibility === "not_eligible"
                  ? "text-[#785800]"
                  : "text-[#52665B]",
            ].join(" ")}
          >

            {eligibility === "eligible" ? (
              <CheckCircle2
                size={17}
                className="shrink-0"
                aria-hidden="true"
              />
            ) : eligibility === "pending" ? (
              <Clock
                size={17}
                className="shrink-0"
                aria-hidden="true"
              />
            ) : (
              <ClipboardList
                size={17}
                className="shrink-0"
                aria-hidden="true"
              />
            )}

            {t(`eligibility.${eligibility}`)}

          </div>
        )}


        {/* =================================================
            FINALIZED RESULTS
        ================================================= */}

        {resultsFinalized && (
          <div
            className={[
              "mt-3 flex items-center gap-2",
              "text-xs font-semibold",
              "text-[#007D36]",
            ].join(" ")}
          >
            <CheckCircle2
              size={16}
              className="shrink-0"
              aria-hidden="true"
            />

            {t("card.resultsFinalized")}
          </div>
        )}


        {/* =================================================
            OFFICIAL WINNER AND PRIZE
        ================================================= */}

        {winner && (
          <div
            className={[
              "mt-5 rounded-xl p-4",
              "border border-[#FFD21A]/60",
              "bg-[#FFD21A]/10",
            ].join(" ")}
          >

            <div
              className={[
                "flex items-center gap-2",
                "text-sm font-bold",
                "text-[#003D24]",
              ].join(" ")}
            >
              <Gift
                size={20}
                className="shrink-0 text-[#007D36]"
                aria-hidden="true"
              />

              {t("card.yourPrize")}
            </div>


            {/* PRIZE INFORMATION */}

            <div className="mt-3 flex items-start gap-3">

              {winner.prize.image && (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={winner.prize.image}
                  alt={winner.prize.name}
                  loading="lazy"
                  decoding="async"
                  className={[
                    "h-16 w-16 shrink-0",
                    "rounded-lg bg-white",
                    "object-contain",
                  ].join(" ")}
                />
              )}

              <div className="min-w-0 flex-1">

                <p
                  className={[
                    "break-words text-sm",
                    "font-bold text-[#003D24]",
                  ].join(" ")}
                >
                  {winner.prize.name}
                </p>

                {winner.prize.description && (
                  <p
                    className={[
                      "mt-1 break-words text-xs",
                      "leading-relaxed text-[#52665B]",
                    ].join(" ")}
                  >
                    {winner.prize.description}
                  </p>
                )}

              </div>

            </div>


            {/* PRIZE SPONSOR */}

            {winner.prize.sponsor && (
              <div
                className={[
                  "mt-3 flex items-center gap-2",
                  "border-t border-[#FFD21A]/40",
                  "pt-3",
                ].join(" ")}
              >

                {winner.prize.sponsor.logo && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={winner.prize.sponsor.logo}
                    alt={winner.prize.sponsor.name}
                    loading="lazy"
                    decoding="async"
                    className={[
                      "h-9 w-9 shrink-0",
                      "rounded-md bg-white",
                      "object-contain p-1",
                    ].join(" ")}
                  />
                )}

                <div className="min-w-0">

                  <p className="text-xs text-[#52665B]">
                    {t("card.sponsoredBy")}
                  </p>

                  <p
                    className={[
                      "break-words text-xs",
                      "font-bold text-[#003D24]",
                    ].join(" ")}
                  >
                    {winner.prize.sponsor.name}
                  </p>

                </div>

              </div>
            )}


            {/* PRIZE DELIVERY */}

            <div className="mt-3">

              {prizeDelivered ? (
                <div
                  className={[
                    "flex items-start gap-2",
                    "text-xs font-semibold",
                    "text-[#007D36]",
                  ].join(" ")}
                >
                  <CheckCircle2
                    size={16}
                    className="shrink-0"
                    aria-hidden="true"
                  />

                  <span>
                    {deliveredAt
                      ? t("card.prizeDeliveredAt", {
                          date: deliveredAt,
                        })
                      : t("statuses.prize_delivered")}
                  </span>
                </div>
              ) : (
                <div
                  className={[
                    "flex items-center gap-2",
                    "text-xs font-semibold",
                    "text-[#785800]",
                  ].join(" ")}
                >
                  <Clock
                    size={16}
                    className="shrink-0"
                    aria-hidden="true"
                  />

                  {t("card.awaitingPrizeDelivery")}
                </div>
              )}

            </div>

          </div>
        )}


        {/* =================================================
            CANCELED CONTEST
        ================================================= */}

        {participation.contest_status === "canceled" && (
          <div
            className={[
              "mt-5 rounded-xl bg-red-50",
              "p-3 text-xs leading-relaxed",
              "text-red-700",
            ].join(" ")}
          >
            {t("card.canceledNotice")}
          </div>
        )}


        {/* =================================================
            ACTIONS
        ================================================= */}

        <div className="mt-auto space-y-2 pt-6">

          {canViewResults && (
            <Link
              href={resultsHref}
              className={[
                "flex w-full items-center",
                "justify-center gap-2",
                "rounded-xl bg-[#007D36]",
                "px-4 py-3",
                "text-center text-sm",
                "font-bold text-white",
                "transition-colors",
                "hover:bg-[#003D24]",
                "focus-visible:outline-2",
                "focus-visible:outline-offset-2",
                "focus-visible:outline-[#007D36]",
              ].join(" ")}
            >
              {t("actions.viewResults")}

              <ArrowRight
                size={17}
                className="shrink-0"
                aria-hidden="true"
              />
            </Link>
          )}

          {canViewContest && (
            <Link
              href={contestHref}
              className={[
                "flex w-full items-center",
                "justify-center gap-2",
                "rounded-xl px-4 py-3",
                "text-center text-sm font-semibold",
                "text-[#007D36]",
                "border border-[#007D36]/20",
                "transition-colors",
                "hover:bg-[#F3FAF6]",
                "focus-visible:outline-2",
                "focus-visible:outline-offset-2",
                "focus-visible:outline-[#007D36]",
              ].join(" ")}
            >
              {t("actions.viewContest")}

              <ArrowRight
                size={16}
                className="shrink-0"
                aria-hidden="true"
              />
            </Link>
          )}

        </div>

      </div>

    </article>
  );
}