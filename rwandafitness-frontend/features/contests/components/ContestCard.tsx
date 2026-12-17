// features/contests/components/ContestCard.tsx

"use client";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import {
  ArrowRight,
  CalendarDays,
  ClipboardList,
  Gift,
  Sparkles,
  Trophy,
} from "lucide-react";

import {Link} from "@/i18n/navigation";

import type {
  Contest,
  ContestLanguage,
} from "../types/contest.types";

import {
  canParticipateInContest,
  formatContestDate,
  getContestDisplayStatus,
} from "../utils/contest.utils";

import ContestStatusBadge from "./ContestStatusBadge";
import ContestCountdown from "./ContestCountdown";

// =========================================================
// TYPES
// =========================================================

interface ContestCardProps {
  contest: Contest;
  onRefresh?: () => void;
  className?: string;
}

// =========================================================
// COMPONENT
// =========================================================

export default function ContestCard({
  contest,
  onRefresh,
  className = "",
}: ContestCardProps) {
  const t = useTranslations("Contests");

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  // -------------------------------------------------------
  // CONTEST INFORMATION
  // -------------------------------------------------------

  const status = getContestDisplayStatus(contest);

  const canParticipate =
    canParticipateInContest(contest);

  const startsAt = formatContestDate(
    contest.starts_at,
    language,
  );

  const endsAt = formatContestDate(
    contest.ends_at,
    language,
  );

  const contestHref =
    `/contests/${encodeURIComponent(contest.slug)}`;

  const participateHref =
    `${contestHref}/participate`;

  // -------------------------------------------------------
  // RENDER
  // -------------------------------------------------------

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

      <div className="relative aspect-[16/10] overflow-hidden bg-[#F3FAF6]">

        <Link
          href={contestHref}
          aria-label={contest.title}
          className="block h-full w-full"
        >
          {contest.cover_image ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={contest.cover_image}
              alt={contest.title}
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
                size={56}
                strokeWidth={1.4}
                className="text-[#FFD21A]"
                aria-hidden="true"
              />

              <span className="text-sm font-semibold">
                RwandaFitness Contests
              </span>

              <span className="sr-only">
                {t("states.noImage")}
              </span>
            </div>
          )}
        </Link>

        {/* STATUS BADGE */}

        <div className="absolute left-3 top-3">
          <ContestStatusBadge status={status} />
        </div>

        {/* FEATURED BADGE */}

        {contest.is_featured && (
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
            <Sparkles
              size={14}
              aria-hidden="true"
            />

            {t("card.featured")}
          </div>
        )}
      </div>

      {/* =================================================
          CARD CONTENT
      ================================================= */}

      <div className="flex flex-1 flex-col p-5">

        {/* CONTEST TYPE */}

        <div
          className={[
            "mb-3 inline-flex w-fit items-center gap-1.5",
            "rounded-full bg-[#F3FAF6]",
            "px-3 py-1 text-xs font-semibold",
            "text-[#007D36]",
          ].join(" ")}
        >
          <ClipboardList
            size={14}
            aria-hidden="true"
          />

          {t("card.quiz")}
        </div>

        {/* TITLE */}

        <h3
          className={[
            "text-xl font-bold leading-snug",
            "text-[#003D24]",
          ].join(" ")}
        >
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
            {contest.title}
          </Link>
        </h3>

        {/* EXCERPT */}

        {contest.excerpt && (
          <p
            className={[
              "mt-3 line-clamp-3",
              "text-sm leading-relaxed",
              "text-[#52665B]",
            ].join(" ")}
          >
            {contest.excerpt}
          </p>
        )}

        {/* =================================================
            QUESTIONS AND PRIZES
        ================================================= */}

        <div
          className={[
            "mt-5 grid grid-cols-2 gap-3",
            "rounded-xl bg-[#F3FAF6] p-3",
          ].join(" ")}
        >
          <div className="flex min-w-0 items-center gap-2">
            <ClipboardList
              size={19}
              className="shrink-0 text-[#007D36]"
              aria-hidden="true"
            />

            <span className="text-xs font-semibold text-[#003D24]">
              {t("card.questions", {
                count: contest.questions_count,
              })}
            </span>
          </div>

          <div className="flex min-w-0 items-center gap-2">
            <Gift
              size={19}
              className="shrink-0 text-[#007D36]"
              aria-hidden="true"
            />

            <span className="text-xs font-semibold text-[#003D24]">
              {t("card.prizes", {
                count: contest.prizes_count,
              })}
            </span>
          </div>
        </div>

        {/* =================================================
            CONTEST DATES
        ================================================= */}

        <div className="mt-4 space-y-2">

          {startsAt && (
            <div className="flex items-center gap-2">
              <CalendarDays
                size={16}
                className="shrink-0 text-[#007D36]"
                aria-hidden="true"
              />

              <span className="text-xs text-[#52665B]">
                {t("card.startsAt", {
                  date: startsAt,
                })}
              </span>
            </div>
          )}

          {endsAt && (
            <div className="flex items-center gap-2">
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
            COUNTDOWN
        ================================================= */}

        {status === "upcoming" && (
          <ContestCountdown
            targetDate={contest.starts_at}
            mode="start"
            compact
            onExpire={onRefresh}
            className="mt-5"
          />
        )}

        {status === "open" && (
          <ContestCountdown
            targetDate={contest.ends_at}
            mode="end"
            compact
            onExpire={onRefresh}
            className="mt-5"
          />
        )}

        {/* =================================================
            RESULTS STATUS
        ================================================= */}

        {status === "completed" &&
          contest.results_are_finalized && (
            <div
              className={[
                "mt-5 flex items-center gap-2",
                "rounded-xl bg-[#F3FAF6] p-3",
                "text-xs font-semibold text-[#007D36]",
              ].join(" ")}
            >
              <Trophy
                size={17}
                aria-hidden="true"
              />

              {t("statuses.resultsFinalized")}
            </div>
          )}

        {(status === "closed" ||
          status === "completed") &&
          !contest.results_are_finalized && (
            <div
              className={[
                "mt-5 rounded-xl",
                "bg-[#FFD21A]/15 p-3",
                "text-xs font-semibold",
                "text-[#785800]",
              ].join(" ")}
            >
              {t("statuses.resultsPending")}
            </div>
          )}

        {/* =================================================
            SPONSORS
        ================================================= */}

        {contest.sponsors.length > 0 && (
        <div className="mt-5 border-t border-[#007D36]/10 pt-4">

            <p className="mb-3 text-xs font-semibold text-[#52665B]">
            {t("sponsors.title")}
            </p>

            <div className="grid gap-2">

            {contest.sponsors
                .slice(0, 4)
                .map(({id, sponsor}) => (

                <div
                    key={id}
                    className={[
                    "flex min-w-0 items-center gap-3",
                    "rounded-xl border border-slate-100",
                    "bg-white p-2.5",
                    "transition-colors",
                    "hover:border-[#007D36]/20",
                    ].join(" ")}
                >

                    {/* SPONSOR LOGO */}

                    <div
                    className={[
                        "flex h-16 w-16 shrink-0",
                        "items-center justify-center",
                        "overflow-hidden rounded-lg",
                        "border border-slate-100",
                        "bg-white p-1",
                    ].join(" ")}
                    >

                    {sponsor.logo ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                        src={sponsor.logo}
                        alt={sponsor.name}
                        loading="lazy"
                        decoding="async"
                        className="h-full w-full object-contain"
                        />
                    ) : (
                        <span
                        aria-hidden="true"
                        className="text-xl font-extrabold text-[#007D36]"
                        >
                        {sponsor.name.trim().charAt(0).toUpperCase()}
                        </span>
                    )}

                    </div>

                    {/* SPONSOR NAME */}

                    <div className="min-w-0 flex-1">

                    <p
                        className={[
                        "break-words text-sm font-bold",
                        "leading-snug text-[#003D24]",
                        ].join(" ")}
                    >
                        {sponsor.name}
                    </p>

                    </div>

                </div>

                ))}

            {contest.sponsors.length > 4 && (
                <span
                className={[
                    "inline-flex w-fit items-center",
                    "rounded-lg bg-[#F3FAF6]",
                    "px-3 py-2 text-xs",
                    "font-bold text-[#007D36]",
                ].join(" ")}
                >
                +{contest.sponsors.length - 4}
                </span>
            )}

            </div>

        </div>
        )}

        {/* =================================================
            ACTIONS
        ================================================= */}

        <div className="mt-auto pt-6">

          {canParticipate && (
            <Link
              href={participateHref}
              className={[
                "flex w-full items-center justify-center",
                "gap-2 rounded-xl bg-[#007D36]",
                "px-4 py-3 text-sm font-bold text-white",
                "transition-colors hover:bg-[#003D24]",
                "focus-visible:outline-2",
                "focus-visible:outline-offset-2",
                "focus-visible:outline-[#007D36]",
              ].join(" ")}
            >
              {t("card.participate")}

              <ArrowRight
                size={17}
                aria-hidden="true"
              />
            </Link>
          )}

          <Link
            href={contestHref}
            className={[
              "flex w-full items-center justify-center",
              "gap-2 rounded-xl px-4 py-3",
              "text-sm font-semibold transition-colors",
              "focus-visible:outline-2",
              "focus-visible:outline-offset-2",
              "focus-visible:outline-[#007D36]",
              canParticipate
                ? "mt-2 text-[#007D36] hover:bg-[#F3FAF6]"
                : [
                    "border border-[#007D36]/20",
                    "text-[#007D36]",
                    "hover:bg-[#F3FAF6]",
                  ].join(" "),
            ].join(" ")}
          >
            {t("card.viewDetails")}

            <ArrowRight
              size={16}
              aria-hidden="true"
            />
          </Link>

        </div>

      </div>
    </article>
  );
}