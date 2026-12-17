// features/contests/components/ContestDetail.tsx

"use client";

import {
  AlertCircle,
  ArrowLeft,
  CheckCircle,
  RefreshCw,
  Trophy,
} from "lucide-react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import {Link} from "@/i18n/navigation";

import type {
  ContestDetail as ContestDetailData,
  ContestLanguage,
} from "../types/contest.types";

import {
  useContest,
} from "../hooks/useContest";

import {
  useContestShare,
} from "../hooks/useContestShare";

import {
  useContestTracking,
} from "../hooks/useContestTracking";

import ContestDetailHero from "./ContestDetailHero";
import ContestOverview from "./ContestOverview";
import ContestPrizes from "./ContestPrizes";
import ContestSponsors from "./ContestSponsors";
import ContestRules from "./ContestRules";

// =========================================================
// TYPES
// =========================================================

interface ContestDetailProps {
  slug: string;

  initialContest?: ContestDetailData | null;

  initialNow?: number;
}

// =========================================================
// STYLES
// =========================================================

const PRIMARY_BUTTON = [
  "inline-flex items-center justify-center gap-2",
  "rounded-xl bg-[#007D36]",
  "px-5 py-3 text-sm font-bold text-white",
  "transition-colors hover:bg-[#003D24]",
  "focus-visible:outline-2",
  "focus-visible:outline-offset-2",
  "focus-visible:outline-[#007D36]",
].join(" ");

const SECONDARY_BUTTON = [
  "inline-flex items-center justify-center gap-2",
  "rounded-xl border border-[#007D36]/20",
  "bg-white px-5 py-3",
  "text-sm font-semibold text-[#007D36]",
  "transition-colors hover:bg-[#F3FAF6]",
  "focus-visible:outline-2",
  "focus-visible:outline-offset-2",
  "focus-visible:outline-[#007D36]",
  "disabled:cursor-not-allowed disabled:opacity-60",
].join(" ");

// =========================================================
// LOADING SKELETON
// =========================================================

function ContestDetailSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="space-y-6 motion-safe:animate-pulse"
    >

      <div className="flex items-center justify-between gap-3">
        <div className="h-5 w-36 rounded-lg bg-[#DCEDE2]" />
        <div className="h-11 w-28 rounded-xl bg-[#DCEDE2]" />
      </div>

      {/* HERO SKELETON */}

      <div
        className={[
          "grid items-start gap-6 rounded-3xl",
          "border border-[#007D36]/10",
          "bg-white p-5 sm:p-8",
          "lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]",
        ].join(" ")}
      >
        <div className="aspect-[4/3] rounded-2xl bg-[#E1F5E8]" />

        <div className="space-y-5">

          <div className="h-7 w-28 rounded-full bg-[#E1F5E8]" />

          <div className="h-10 w-4/5 rounded-lg bg-[#DCEDE2]" />

          <div className="h-10 w-3/5 rounded-lg bg-[#DCEDE2]" />

          <div className="space-y-3">
            <div className="h-4 w-full rounded bg-[#E1F5E8]" />
            <div className="h-4 w-full rounded bg-[#E1F5E8]" />
            <div className="h-4 w-2/3 rounded bg-[#E1F5E8]" />
          </div>

          <div className="h-20 rounded-xl bg-[#F3FAF6]" />

          <div className="h-12 rounded-xl bg-[#DCEDE2]" />

          <div className="h-12 rounded-xl bg-[#E1F5E8]" />

        </div>
      </div>

      {/* OVERVIEW SKELETON */}

      <div className="grid gap-6 lg:grid-cols-[1.6fr_1fr]">

        <div className="space-y-4 rounded-2xl bg-white p-6">

          <div className="h-7 w-48 rounded-lg bg-[#DCEDE2]" />

          <div className="h-4 rounded bg-[#E1F5E8]" />

          <div className="h-4 rounded bg-[#E1F5E8]" />

          <div className="h-4 w-3/4 rounded bg-[#E1F5E8]" />

        </div>

        <div className="h-48 rounded-2xl bg-white" />

      </div>

    </div>
  );
}

// =========================================================
// MAIN COMPONENT
// =========================================================

export default function ContestDetail({
  slug,
  initialContest = null,
  initialNow,
}: ContestDetailProps) {
  const t = useTranslations("Contests");

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  // =======================================================
  // LOAD CONTEST
  // =======================================================

  const {
    contest,
    loading,
    refreshing,
    error,
    notFound,
    displayStatus,
    canParticipate,
    refresh,
  } = useContest({
    slug,
    language,
    initialContest,
    initialNow,
  });

  // =======================================================
  // CONTEST SHARE
  // =======================================================

  const {
    sharing,
    copied,
    shared,
    error: shareError,
    share,
    reset: resetShare,
  } = useContestShare({
    slug: contest?.slug ?? slug,
    title: contest?.title ?? "",
    excerpt: contest?.excerpt,
  });

  // =======================================================
  // CONTEST VIEW TRACKING
  // =======================================================

  useContestTracking({
    slug: contest?.slug ?? slug,

    enabled:
      contest !== null &&
      !loading &&
      !error,
  });

  // =======================================================
  // SHARE HANDLER
  // =======================================================

  function handleShare(): void {
    if (
      !contest ||
      sharing ||
      error
    ) {
      return;
    }

    void share();
  }

  // =======================================================
  // ERROR MESSAGE
  // =======================================================

  const errorMessage =
    error?.isRateLimited
      ? t("errors.rateLimited")
      : error?.isForbidden
        ? t("errors.forbidden")
        : error?.isUnauthorized
          ? t("errors.unauthorized")
          : error?.isServerError
            ? t("errors.server")
            : error?.isNetworkError
              ? t("errors.network")
              : t("errors.loadFailed");

  // =======================================================
  // INITIAL LOADING
  // =======================================================

  if (loading) {
    return (
      <div
        role="status"
        aria-busy="true"
      >
        <span className="sr-only">
          {t("states.loadingContest")}
        </span>

        <ContestDetailSkeleton />
      </div>
    );
  }

  // =======================================================
  // CONTEST NOT FOUND
  // =======================================================

  if (notFound) {
    return (
      <section
        className={[
          "flex min-h-[420px] flex-col",
          "items-center justify-center",
          "rounded-3xl border",
          "border-[#007D36]/10",
          "bg-white px-6 py-12 text-center",
        ].join(" ")}
      >

        <div
          className={[
            "mb-6 flex h-24 w-24",
            "items-center justify-center",
            "rounded-full bg-[#F3FAF6]",
          ].join(" ")}
        >
          <Trophy
            size={44}
            strokeWidth={1.5}
            className="text-[#007D36]"
            aria-hidden="true"
          />
        </div>

        <h1 className="text-2xl font-extrabold text-[#003D24]">
          {t("states.notFound")}
        </h1>

        <Link
          href="/contests"
          className={`${PRIMARY_BUTTON} mt-7`}
        >
          <ArrowLeft
            size={18}
            aria-hidden="true"
          />

          {t("actions.backToContests")}
        </Link>

      </section>
    );
  }

  // =======================================================
  // INITIAL REQUEST ERROR
  // =======================================================

  if (!contest || !displayStatus) {
    return (
      <section
        className={[
          "flex min-h-[420px] flex-col",
          "items-center justify-center",
          "rounded-3xl border",
          "border-[#007D36]/10",
          "bg-white px-6 py-12 text-center",
        ].join(" ")}
      >

        <div
          className={[
            "mb-6 flex h-20 w-20",
            "items-center justify-center",
            "rounded-full bg-red-50",
          ].join(" ")}
        >
          <AlertCircle
            size={38}
            className="text-red-600"
            aria-hidden="true"
          />
        </div>

        <h1
          role="alert"
          className={[
            "max-w-lg text-xl font-bold",
            "text-[#003D24]",
          ].join(" ")}
        >
          {error
            ? errorMessage
            : t("states.unavailable")}
        </h1>

        <div className="mt-7 flex flex-wrap justify-center gap-3">

          <button
            type="button"
            onClick={refresh}
            className={PRIMARY_BUTTON}
          >
            <RefreshCw
              size={18}
              aria-hidden="true"
            />

            {t("actions.retry")}
          </button>

          <Link
            href="/contests"
            className={SECONDARY_BUTTON}
          >
            <ArrowLeft
              size={18}
              aria-hidden="true"
            />

            {t("actions.backToContests")}
          </Link>

        </div>

      </section>
    );
  }

  // =======================================================
  // CONTEST CONTENT
  // =======================================================

  return (
    <div className="min-w-0 space-y-4 sm:space-y-6">

      {/* ===============================================
          BACK NAVIGATION AND REFRESH
      =============================================== */}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/contests"
          className={[
            "inline-flex items-center gap-2",
            "rounded-lg text-sm font-semibold",
            "text-[#007D36] hover:text-[#003D24]",
            "transition-colors focus-visible:outline-2",
            "focus-visible:outline-offset-4",
            "focus-visible:outline-[#007D36]",
          ].join(" ")}
        >
          <ArrowLeft size={18} aria-hidden="true" />

          {t("actions.backToContests")}
        </Link>

        <div className="ml-auto flex flex-wrap items-center justify-end gap-2">

          {refreshing && (
            <span role="status" className="sr-only">
              {t("states.loadingContest")}
            </span>
          )}

          <button
            type="button"
            onClick={refresh}
            disabled={refreshing}
            className={SECONDARY_BUTTON}
          >
            <RefreshCw
              size={17}
              className={
                refreshing
                  ? "motion-safe:animate-spin"
                  : undefined
              }
              aria-hidden="true"
            />

            {t("actions.refresh")}
          </button>

        </div>
      </div>

      {/* ===============================================
          BACKGROUND REFRESH ERROR
      =============================================== */}

      {error && (
        <div
          role="alert"
          className={[
            "flex flex-wrap items-center",
            "justify-between gap-4",
            "rounded-xl border border-red-200",
            "bg-red-50 p-4",
          ].join(" ")}
        >

          <div className="flex items-start gap-3">

            <AlertCircle
              size={21}
              className="shrink-0 text-red-600"
              aria-hidden="true"
            />

            <p className="text-sm font-medium text-red-700">
              {errorMessage}
            </p>

          </div>

          <button
            type="button"
            onClick={refresh}
            disabled={refreshing}
            className={SECONDARY_BUTTON}
          >
            {t("actions.retry")}
          </button>

        </div>
      )}

      {/* ===============================================
          CONTEST HERO
      =============================================== */}

      <ContestDetailHero
        contest={contest}
        displayStatus={displayStatus}
        canParticipate={
          canParticipate &&
          !refreshing &&
          !error
        }
        onShare={
          error
            ? undefined
            : handleShare
        }
      />

      {/* ===============================================
          SHARE SUCCESS
      =============================================== */}

      {copied && (
        <div
          role="status"
          className={[
            "flex items-center justify-between gap-3",
            "rounded-xl border",
            "border-[#007D36]/15",
            "bg-[#E1F5E8] p-4",
          ].join(" ")}
        >

          <div className="flex items-center gap-3">

            <CheckCircle
              size={22}
              className="shrink-0 text-[#007D36]"
              aria-hidden="true"
            />

            <span className="text-sm font-semibold text-[#003D24]">
              {t("actions.linkCopied")}
            </span>

          </div>

          <button
            type="button"
            onClick={resetShare}
            className="text-sm font-semibold text-[#007D36] hover:underline"
          >
            {t("actions.close")}
          </button>

        </div>
      )}

      {shared && (
        <span
          role="status"
          className="sr-only"
        >
          {t("actions.share")}
        </span>
      )}

      {/* ===============================================
          SHARE ERROR
      =============================================== */}

      {shareError && (
        <div
          role="alert"
          className={[
            "flex flex-wrap items-center",
            "justify-between gap-3",
            "rounded-xl border border-red-200",
            "bg-red-50 p-4",
          ].join(" ")}
        >

          <div className="flex items-center gap-3">

            <AlertCircle
              size={21}
              className="shrink-0 text-red-600"
              aria-hidden="true"
            />

            <span className="text-sm font-medium text-red-700">
              {t("errors.shareFailed")}
            </span>

          </div>

          <button
            type="button"
            onClick={resetShare}
            className="text-sm font-semibold text-red-700 hover:underline"
          >
            {t("actions.close")}
          </button>

        </div>
      )}

      {/* ===============================================
          CONTEST OVERVIEW
      =============================================== */}

      <ContestOverview
        contest={contest}
      />

      {/* ===============================================
          CONTEST PRIZES
      =============================================== */}

      <ContestPrizes
        prizes={contest.prizes}
      />

      {/* ===============================================
          CONTEST SPONSORS
      =============================================== */}

      <ContestSponsors
        contestSlug={contest.slug}
        sponsors={contest.sponsors}
      />

      {/* ===============================================
          CONTEST RULES
      =============================================== */}

      <ContestRules
        rules={contest.rules}
      />

    </div>
  );
}