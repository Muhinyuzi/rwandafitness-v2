// features/contests/components/ContestList.tsx

"use client";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
  RefreshCw,
  Sparkles,
  Trophy,
} from "lucide-react";

import {
  CONTEST_FILTERS,
} from "../constants/contest.constants";

import type {
  ContestFilter,
} from "../constants/contest.constants";

import type {
  ContestLanguage,
} from "../types/contest.types";

import {
  useContests,
} from "../hooks/useContests";

import ContestCard from "./ContestCard";

// =========================================================
// CONFIGURATION
// =========================================================

const FILTER_LABELS: Record<
  ContestFilter,
  "all" | "current" | "upcoming" | "past"
> = {
  all: "all",
  current: "current",
  upcoming: "upcoming",
  past: "past",
};

const MAX_FEATURED_CONTESTS = 3;

// =========================================================
// LOADING SKELETON
// =========================================================

function ContestCardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className={[
        "animate-pulse overflow-hidden",
        "rounded-2xl border",
        "border-[#007D36]/10 bg-white",
      ].join(" ")}
    >
      <div className="aspect-[16/10] bg-[#E2EFE7]" />

      <div className="space-y-4 p-5">
        <div className="h-5 w-24 rounded-full bg-[#E2EFE7]" />

        <div className="h-6 w-4/5 rounded bg-[#E2EFE7]" />

        <div className="space-y-2">
          <div className="h-4 w-full rounded bg-[#E2EFE7]" />
          <div className="h-4 w-5/6 rounded bg-[#E2EFE7]" />
          <div className="h-4 w-2/3 rounded bg-[#E2EFE7]" />
        </div>

        <div className="h-14 rounded-xl bg-[#F3FAF6]" />

        <div className="h-4 w-2/3 rounded bg-[#E2EFE7]" />

        <div className="h-24 rounded-xl bg-[#F3FAF6]" />

        <div className="h-11 rounded-xl bg-[#E2EFE7]" />
      </div>
    </div>
  );
}

// =========================================================
// COMPONENT
// =========================================================

export default function ContestList() {
  const t = useTranslations("Contests");

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  const {
    featuredContests,
    visibleContests,

    loading,
    refreshing,
    error,

    filter,
    setFilter,

    page,
    totalPages,
    filteredCount,

    hasPreviousPage,
    hasNextPage,

    previousPage,
    nextPage,
    goToPage,

    refresh,
  } = useContests({
    language,
    pageSize: 9,
  });

  // -------------------------------------------------------
  // ERROR MESSAGE
  // -------------------------------------------------------

  const errorMessage = error
    ? error.isRateLimited
      ? t("errors.rateLimited")
      : error.isServerError
        ? t("errors.server")
        : error.code === "network_error"
          ? t("errors.network")
          : t("errors.loadFailed")
    : null;

  // -------------------------------------------------------
  // FEATURED CONTESTS
  // -------------------------------------------------------

  const displayedFeaturedContests =
    featuredContests.slice(
      0,
      MAX_FEATURED_CONTESTS,
    );

  const showFeatured =
    !loading &&
    filter === "all" &&
    page === 1 &&
    displayedFeaturedContests.length > 0;

  // -------------------------------------------------------
  // PAGINATION NUMBERS
  // -------------------------------------------------------

  const paginationStart = Math.max(
    1,
    Math.min(page - 2, totalPages - 4),
  );

  const paginationEnd = Math.min(
    totalPages,
    paginationStart + 4,
  );

  const paginationNumbers = Array.from(
    {
      length:
        paginationEnd - paginationStart + 1,
    },
    (_, index) => paginationStart + index,
  );

  const numberFormatter =
    new Intl.NumberFormat(language);

  // -------------------------------------------------------
  // RENDER
  // -------------------------------------------------------

  return (
    <div className="space-y-10">

      {/* =================================================
          FEATURED CONTESTS
      ================================================= */}

      {showFeatured && (
        <section
          aria-labelledby="featured-contests-title"
          className={[
            "rounded-3xl border",
            "border-[#007D36]/10",
            "bg-[#F3FAF6]",
            "p-4 sm:p-6 lg:p-8",
          ].join(" ")}
        >
          <div className="mb-6 flex items-center gap-3">

            <div
              className={[
                "flex h-11 w-11 shrink-0",
                "items-center justify-center",
                "rounded-xl bg-[#FFD21A]",
                "text-[#003D24]",
              ].join(" ")}
            >
              <Sparkles
                size={22}
                aria-hidden="true"
              />
            </div>

            <h2
              id="featured-contests-title"
              className={[
                "text-xl font-bold",
                "text-[#003D24] sm:text-2xl",
              ].join(" ")}
            >
              {t("list.featured")}
            </h2>

          </div>

          <div
            className={[
              "grid grid-cols-1 gap-5",
              "md:grid-cols-2 xl:grid-cols-3",
            ].join(" ")}
          >
            {displayedFeaturedContests.map(
              (contest) => (
                <ContestCard
                  key={contest.id}
                  contest={contest}
                  onRefresh={refresh}
                />
              ),
            )}
          </div>
        </section>
      )}

      {/* =================================================
          MAIN CONTEST LIST
      ================================================= */}

      <section
        aria-labelledby="contest-list-title"
        aria-busy={loading || refreshing}
        className="space-y-6"
      >

        {/* SECTION HEADER */}

        <div
          className={[
            "flex flex-wrap items-center",
            "justify-between gap-4",
          ].join(" ")}
        >
          <h2
            id="contest-list-title"
            className={[
              "text-2xl font-bold",
              "text-[#003D24] sm:text-3xl",
            ].join(" ")}
          >
            {t("list.title")}
          </h2>

          <button
            type="button"
            onClick={refresh}
            disabled={loading || refreshing}
            aria-label={t("actions.refresh")}
            title={t("actions.refresh")}
            className={[
              "inline-flex items-center",
              "justify-center gap-2",
              "rounded-xl border",
              "border-[#007D36]/20 bg-white",
              "px-4 py-2.5 text-sm font-semibold",
              "text-[#007D36]",
              "transition-colors",
              "hover:bg-[#F3FAF6]",
              "disabled:cursor-not-allowed",
              "disabled:opacity-50",
              "focus-visible:outline-2",
              "focus-visible:outline-offset-2",
              "focus-visible:outline-[#007D36]",
            ].join(" ")}
          >
            <RefreshCw
              size={17}
              aria-hidden="true"
              className={
                refreshing
                  ? "animate-spin"
                  : ""
              }
            />

            {t("actions.refresh")}
          </button>
        </div>

        {/* =================================================
            FILTERS
        ================================================= */}

        <div
          className={[
            "flex flex-wrap items-center gap-2",
            "rounded-2xl border",
            "border-[#007D36]/10",
            "bg-white p-2",
          ].join(" ")}
        >
          {CONTEST_FILTERS.map((item) => {
            const isActive = filter === item;

            return (
              <button
                key={item}
                type="button"
                onClick={() => setFilter(item)}
                aria-pressed={isActive}
                className={[
                  "rounded-xl px-4 py-2.5",
                  "text-sm font-semibold",
                  "transition-colors",
                  "focus-visible:outline-2",
                  "focus-visible:outline-offset-2",
                  "focus-visible:outline-[#007D36]",
                  isActive
                    ? [
                        "bg-[#007D36]",
                        "text-white",
                        "shadow-sm",
                      ].join(" ")
                    : [
                        "text-[#52665B]",
                        "hover:bg-[#F3FAF6]",
                        "hover:text-[#007D36]",
                      ].join(" "),
                ].join(" ")}
              >
                {t(`list.${FILTER_LABELS[item]}`)}
              </button>
            );
          })}
        </div>

        {/* =================================================
            REFRESHING INDICATOR
        ================================================= */}

        {refreshing && (
          <div
            role="status"
            className={[
              "flex items-center gap-2",
              "text-sm text-[#52665B]",
            ].join(" ")}
          >
            <LoaderCircle
              size={17}
              aria-hidden="true"
              className="animate-spin text-[#007D36]"
            />

            {t("states.loadingContests")}
          </div>
        )}

        {/* =================================================
            ERROR STATE
        ================================================= */}

        {errorMessage && (
          <div
            role="alert"
            className={[
              "flex flex-col gap-4",
              "rounded-2xl border",
              "border-red-200 bg-red-50 p-5",
              "sm:flex-row sm:items-center",
              "sm:justify-between",
            ].join(" ")}
          >
            <div className="flex items-start gap-3">
              <AlertCircle
                size={22}
                aria-hidden="true"
                className="shrink-0 text-red-600"
              />

              <p className="text-sm font-medium text-red-700">
                {errorMessage}
              </p>
            </div>

            <button
              type="button"
              onClick={refresh}
              disabled={refreshing}
              className={[
                "inline-flex items-center",
                "justify-center gap-2",
                "rounded-xl border border-red-200",
                "bg-white px-4 py-2.5",
                "text-sm font-semibold text-red-700",
                "hover:bg-red-100",
                "disabled:opacity-50",
              ].join(" ")}
            >
              <RefreshCw
                size={16}
                aria-hidden="true"
              />

              {t("actions.retry")}
            </button>
          </div>
        )}

        {/* =================================================
            INITIAL LOADING
        ================================================= */}

        {loading && (
          <div role="status">

            <span className="sr-only">
              {t("states.loadingContests")}
            </span>

            <div
              className={[
                "grid grid-cols-1 gap-6",
                "md:grid-cols-2 xl:grid-cols-3",
              ].join(" ")}
            >
              {Array.from(
                {length: 6},
                (_, index) => (
                  <ContestCardSkeleton
                    key={index}
                  />
                ),
              )}
            </div>
          </div>
        )}

        {/* =================================================
            EMPTY STATE
        ================================================= */}

        {!loading &&
          !error &&
          filteredCount === 0 && (
            <div
              className={[
                "flex min-h-72 flex-col",
                "items-center justify-center",
                "rounded-3xl border border-dashed",
                "border-[#007D36]/20",
                "bg-white p-8 text-center",
              ].join(" ")}
            >
              <div
                className={[
                  "mb-5 flex h-20 w-20",
                  "items-center justify-center",
                  "rounded-full bg-[#F3FAF6]",
                  "text-[#007D36]",
                ].join(" ")}
              >
                <Trophy
                  size={36}
                  strokeWidth={1.5}
                  aria-hidden="true"
                />
              </div>

              <p
                className={[
                  "max-w-md text-base",
                  "font-medium text-[#52665B]",
                ].join(" ")}
              >
                {t("list.empty")}
              </p>

              {filter !== "all" && (
                <button
                  type="button"
                  onClick={() => setFilter("all")}
                  className={[
                    "mt-5 rounded-xl",
                    "bg-[#007D36] px-5 py-3",
                    "text-sm font-semibold text-white",
                    "hover:bg-[#003D24]",
                  ].join(" ")}
                >
                  {t("list.all")}
                </button>
              )}
            </div>
          )}

        {/* =================================================
            CONTEST GRID
        ================================================= */}

        {!loading &&
          visibleContests.length > 0 && (
            <div
              className={[
                "grid grid-cols-1 gap-6",
                "md:grid-cols-2 xl:grid-cols-3",
              ].join(" ")}
            >
              {visibleContests.map((contest) => (
                <ContestCard
                  key={contest.id}
                  contest={contest}
                  onRefresh={refresh}
                />
              ))}
            </div>
          )}

        {/* =================================================
            PAGINATION
        ================================================= */}

        {!loading &&
          filteredCount > 0 &&
          totalPages > 1 && (
            <nav
              aria-label={t("list.title")}
              className={[
                "flex flex-wrap items-center",
                "justify-center gap-2 pt-4",
              ].join(" ")}
            >

              {/* PREVIOUS PAGE */}

              <button
                type="button"
                onClick={previousPage}
                disabled={!hasPreviousPage}
                aria-label={t("list.previous")}
                title={t("list.previous")}
                className={[
                  "flex h-11 w-11 items-center",
                  "justify-center rounded-xl",
                  "border border-[#007D36]/20",
                  "bg-white text-[#007D36]",
                  "hover:bg-[#F3FAF6]",
                  "disabled:cursor-not-allowed",
                  "disabled:opacity-40",
                ].join(" ")}
              >
                <ChevronLeft
                  size={20}
                  aria-hidden="true"
                />
              </button>

              {/* PAGE NUMBERS */}

              {paginationNumbers.map(
                (pageNumber) => (
                  <button
                    key={pageNumber}
                    type="button"
                    onClick={() =>
                      goToPage(pageNumber)
                    }
                    aria-current={
                      pageNumber === page
                        ? "page"
                        : undefined
                    }
                    className={[
                      "flex h-11 min-w-11",
                      "items-center justify-center",
                      "rounded-xl border px-3",
                      "text-sm font-semibold",
                      "transition-colors",
                      pageNumber === page
                        ? [
                            "border-[#007D36]",
                            "bg-[#007D36]",
                            "text-white",
                          ].join(" ")
                        : [
                            "border-[#007D36]/20",
                            "bg-white text-[#007D36]",
                            "hover:bg-[#F3FAF6]",
                          ].join(" "),
                    ].join(" ")}
                  >
                    {numberFormatter.format(
                      pageNumber,
                    )}
                  </button>
                ),
              )}

              {/* NEXT PAGE */}

              <button
                type="button"
                onClick={nextPage}
                disabled={!hasNextPage}
                aria-label={t("list.next")}
                title={t("list.next")}
                className={[
                  "flex h-11 w-11 items-center",
                  "justify-center rounded-xl",
                  "border border-[#007D36]/20",
                  "bg-white text-[#007D36]",
                  "hover:bg-[#F3FAF6]",
                  "disabled:cursor-not-allowed",
                  "disabled:opacity-40",
                ].join(" ")}
              >
                <ChevronRight
                  size={20}
                  aria-hidden="true"
                />
              </button>

            </nav>
          )}

      </section>

    </div>
  );
}