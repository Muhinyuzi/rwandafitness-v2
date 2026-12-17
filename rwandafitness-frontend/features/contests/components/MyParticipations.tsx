// features/contests/components/MyParticipations.tsx

"use client";

import {
  useEffect,
  useRef,
} from "react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import {
  AlertCircle,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  LoaderCircle,
  LockKeyhole,
  RefreshCw,
  Trophy,
} from "lucide-react";

import {
  Link,
  useRouter,
} from "@/i18n/navigation";

import {
  buildAuthHref,
} from "@/lib/auth-redirect";

import type {
  ContestLanguage,
} from "../types/contest.types";

import {
  useMyParticipations,
} from "../hooks/useMyParticipations";

import ParticipationCard from "./ParticipationCard";


// =========================================================
// CONFIGURATION
// =========================================================

const MY_PARTICIPATIONS_PATH = "/my-participations";

const MAX_VISIBLE_PAGES = 5;

const SKELETON_COUNT = 6;


// =========================================================
// SHARED STYLES
// =========================================================

const GRID_CLASS_NAME = [
  "grid grid-cols-1 gap-6",
  "md:grid-cols-2 xl:grid-cols-3",
].join(" ");

const PRIMARY_BUTTON_CLASS_NAME = [
  "inline-flex items-center justify-center gap-2",
  "rounded-xl bg-[#007D36]",
  "px-5 py-3 text-sm font-bold text-white",
  "transition-colors hover:bg-[#003D24]",
  "focus-visible:outline-2",
  "focus-visible:outline-offset-2",
  "focus-visible:outline-[#007D36]",
  "disabled:cursor-not-allowed",
  "disabled:opacity-50",
].join(" ");

const SECONDARY_BUTTON_CLASS_NAME = [
  "inline-flex items-center justify-center gap-2",
  "rounded-xl border border-[#007D36]/20",
  "bg-white px-4 py-2.5",
  "text-sm font-semibold text-[#007D36]",
  "transition-colors hover:bg-[#F3FAF6]",
  "focus-visible:outline-2",
  "focus-visible:outline-offset-2",
  "focus-visible:outline-[#007D36]",
  "disabled:cursor-not-allowed",
  "disabled:opacity-50",
].join(" ");

const PAGINATION_BUTTON_CLASS_NAME = [
  "flex h-11 min-w-11 items-center",
  "justify-center rounded-xl border px-3",
  "text-sm font-semibold transition-colors",
  "focus-visible:outline-2",
  "focus-visible:outline-offset-2",
  "focus-visible:outline-[#007D36]",
  "disabled:cursor-not-allowed",
  "disabled:opacity-40",
].join(" ");


// =========================================================
// LOADING SKELETON
// =========================================================

function ParticipationCardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className={[
        "animate-pulse overflow-hidden",
        "rounded-2xl border",
        "border-[#007D36]/10 bg-white",
        "motion-reduce:animate-none",
      ].join(" ")}
    >

      <div className="aspect-[16/10] bg-[#E2EFE7]" />

      <div className="space-y-4 p-5">

        <div className="h-5 w-28 rounded-full bg-[#E2EFE7]" />

        <div className="h-6 w-4/5 rounded bg-[#E2EFE7]" />

        <div className="h-6 w-36 rounded-full bg-[#E2EFE7]" />

        <div className="space-y-2">
          <div className="h-4 w-4/5 rounded bg-[#E2EFE7]" />

          <div className="h-4 w-2/3 rounded bg-[#E2EFE7]" />
        </div>

        <div className="h-24 rounded-xl bg-[#F3FAF6]" />

        <div className="h-4 w-3/5 rounded bg-[#E2EFE7]" />

        <div className="h-11 rounded-xl bg-[#E2EFE7]" />

      </div>

    </div>
  );
}


// =========================================================
// COMPONENT
// =========================================================

export default function MyParticipations() {

  const t = useTranslations(
    "Contests.myParticipations",
  );

  const tContests = useTranslations("Contests");

  const locale = useLocale();

  const router = useRouter();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  const headingRef =
    useRef<HTMLHeadingElement>(null);


  // =======================================================
  // PERSONAL PARTICIPATIONS
  // =======================================================

  const {
    authReady,
    isAuthenticated,
    authenticationRequired,

    participations,

    loading,
    refreshing,
    checked,
    isEmpty,

    error,

    page,
    pageSize,
    totalCount,
    totalPages,

    hasPreviousPage,
    hasNextPage,

    previousPage,
    nextPage,
    goToPage,

    refresh,
  } = useMyParticipations({
    language,
  });


  // =======================================================
  // AUTHENTICATION REDIRECT
  // =======================================================

  const loginHref = buildAuthHref(
    "/login",
    MY_PARTICIPATIONS_PATH,
  );

  useEffect(() => {

    if (!authReady || !authenticationRequired) {
      return;
    }

    router.replace(loginHref);

  }, [
    authReady,
    authenticationRequired,
    loginHref,
    router,
  ]);


  // =======================================================
  // VIEW STATE
  // =======================================================

  const checkingAuthentication = !authReady;

  const redirectingToLogin =
    authReady &&
    authenticationRequired;

  const canDisplayHistory =
    authReady &&
    isAuthenticated &&
    !authenticationRequired;

  const isBusy =
    checkingAuthentication ||
    redirectingToLogin ||
    loading ||
    refreshing;

  const hasLoadedData =
    checked ||
    (
      refreshing &&
      participations.length > 0
    );


  // =======================================================
  // ERROR MESSAGE
  // =======================================================

  const errorMessage =
    error && !authenticationRequired
      ? error.isForbidden
        ? t("errors.forbidden")
        : error.isRateLimited
          ? tContests("errors.rateLimited")
          : error.isServerError
            ? tContests("errors.server")
            : error.isNetworkError
              ? tContests("errors.network")
              : error.code === "invalid_response"
                ? t("errors.invalidResponse")
                : t("errors.loadFailed")
      : null;


  // =======================================================
  // NUMBER FORMATTING
  // =======================================================

  const numberFormatter =
    new Intl.NumberFormat(language);


  // =======================================================
  // PAGINATION NUMBERS
  // =======================================================

  const paginationStart = Math.max(
    1,
    Math.min(
      page - Math.floor(MAX_VISIBLE_PAGES / 2),
      totalPages - MAX_VISIBLE_PAGES + 1,
    ),
  );

  const paginationEnd = Math.min(
    totalPages,
    paginationStart + MAX_VISIBLE_PAGES - 1,
  );

  const paginationNumbers = Array.from(
    {
      length: Math.max(
        0,
        paginationEnd - paginationStart + 1,
      ),
    },
    (_, index) => paginationStart + index,
  );


  // =======================================================
  // DISPLAYED RANGE
  // =======================================================

  const firstDisplayedItem =
    participations.length > 0
      ? (page - 1) * pageSize + 1
      : 0;

  const lastDisplayedItem =
    participations.length > 0
      ? Math.min(
          firstDisplayedItem +
            participations.length - 1,
          totalCount,
        )
      : 0;


  // =======================================================
  // PAGINATION NAVIGATION
  // =======================================================

  function focusHistoryHeading() {

    const heading = headingRef.current;

    if (!heading) {
      return;
    }

    heading.focus({
      preventScroll: true,
    });

    heading.scrollIntoView({
      behavior: "instant",
      block: "start",
    });
  }

  function handleGoToPage(
    requestedPage: number,
  ) {

    if (
      isBusy ||
      !canDisplayHistory ||
      requestedPage === page ||
      requestedPage < 1 ||
      requestedPage > totalPages
    ) {
      return;
    }

    goToPage(requestedPage);

    focusHistoryHeading();
  }

  function handlePreviousPage() {

    if (
      isBusy ||
      !canDisplayHistory ||
      !hasPreviousPage
    ) {
      return;
    }

    previousPage();

    focusHistoryHeading();
  }

  function handleNextPage() {

    if (
      isBusy ||
      !canDisplayHistory ||
      !hasNextPage
    ) {
      return;
    }

    nextPage();

    focusHistoryHeading();
  }


  // =======================================================
  // RENDER
  // =======================================================

  return (
    <section
      aria-labelledby="my-participations-title"
      aria-busy={isBusy}
      className="min-w-0 space-y-6"
    >

      {/* =================================================
          PAGE HEADER
      ================================================= */}

      <div
        className={[
          "rounded-3xl border",
          "border-[#007D36]/10",
          "bg-[#F3FAF6]",
          "p-5 sm:p-7 lg:p-8",
        ].join(" ")}
      >

        <div
          className={[
            "flex flex-col gap-5",
            "sm:flex-row sm:items-start",
            "sm:justify-between",
          ].join(" ")}
        >

          <div className="flex min-w-0 items-start gap-4">

            <div
              className={[
                "flex h-12 w-12 shrink-0",
                "items-center justify-center",
                "rounded-xl bg-[#FFD21A]",
                "text-[#003D24]",
              ].join(" ")}
            >
              <ClipboardList
                size={25}
                aria-hidden="true"
              />
            </div>

            <div className="min-w-0">

              <h1
                id="my-participations-title"
                ref={headingRef}
                tabIndex={-1}
                className={[
                  "scroll-mt-28 break-words",
                  "text-2xl font-bold",
                  "text-[#003D24]",
                  "sm:text-3xl",
                  "focus:outline-none",
                ].join(" ")}
              >
                {t("title")}
              </h1>

              <p
                className={[
                  "mt-2 max-w-2xl",
                  "text-sm leading-relaxed",
                  "text-[#52665B]",
                  "sm:text-base",
                ].join(" ")}
              >
                {t("description")}
              </p>

            </div>

          </div>

          {canDisplayHistory && (
            <button
              type="button"
              onClick={refresh}
              disabled={isBusy}
              className={[
                SECONDARY_BUTTON_CLASS_NAME,
                "w-full shrink-0 sm:w-auto",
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

              {tContests("actions.refresh")}
            </button>
          )}

        </div>


        {/* TOTAL PARTICIPATIONS */}

        {canDisplayHistory && hasLoadedData && (
          <div
            aria-live="polite"
            className={[
              "mt-5 flex flex-wrap",
              "items-center gap-2",
              "border-t border-[#007D36]/10",
              "pt-4 text-sm font-semibold",
              "text-[#007D36]",
            ].join(" ")}
          >
            <ClipboardList
              size={17}
              aria-hidden="true"
            />

            {t("summary.total", {
              count: totalCount,
            })}
          </div>
        )}

      </div>


      {/* =================================================
          AUTHENTICATION CHECK
      ================================================= */}

      {checkingAuthentication && (
        <div
          role="status"
          className={[
            "flex min-h-64 flex-col",
            "items-center justify-center gap-4",
            "rounded-3xl border",
            "border-[#007D36]/10",
            "bg-white p-6 text-center",
          ].join(" ")}
        >
          <LoaderCircle
            size={32}
            className="animate-spin text-[#007D36]"
            aria-hidden="true"
          />

          <p className="text-sm text-[#52665B]">
            {t("states.checkingAuthentication")}
          </p>
        </div>
      )}


      {/* =================================================
          AUTHENTICATION REQUIRED
      ================================================= */}

      {redirectingToLogin && (
        <div
          role="status"
          className={[
            "flex min-h-72 flex-col",
            "items-center justify-center",
            "rounded-3xl border",
            "border-[#007D36]/10",
            "bg-white p-6 text-center",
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
            <LockKeyhole
              size={34}
              strokeWidth={1.5}
              aria-hidden="true"
            />
          </div>

          <h2 className="text-xl font-bold text-[#003D24]">
            {t("states.authenticationRequired")}
          </h2>

          <p
            className={[
              "mt-2 max-w-md",
              "text-sm leading-relaxed",
              "text-[#52665B]",
            ].join(" ")}
          >
            {t("states.redirectingToLogin")}
          </p>

          <Link
            href={loginHref}
            className={[
              PRIMARY_BUTTON_CLASS_NAME,
              "mt-5",
            ].join(" ")}
          >
            {t("actions.login")}

            <ArrowRight
              size={17}
              aria-hidden="true"
            />
          </Link>

        </div>
      )}


      {/* =================================================
          PRIVATE HISTORY
      ================================================= */}

      {canDisplayHistory && (
        <>

          {/* REFRESHING INDICATOR */}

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
                className="animate-spin text-[#007D36]"
                aria-hidden="true"
              />

              {t("states.refreshing")}
            </div>
          )}


          {/* =============================================
              ERROR STATE
          ============================================= */}

          {errorMessage && (
            <div
              role="alert"
              className={[
                "flex flex-col gap-4",
                "rounded-2xl border",
                "border-red-200 bg-red-50",
                "p-5 sm:flex-row",
                "sm:items-center",
                "sm:justify-between",
              ].join(" ")}
            >

              <div className="flex min-w-0 items-start gap-3">

                <AlertCircle
                  size={22}
                  className="shrink-0 text-red-600"
                  aria-hidden="true"
                />

                <div className="min-w-0">

                  <h2 className="text-sm font-bold text-red-800">
                    {t("errors.title")}
                  </h2>

                  <p className="mt-1 text-sm text-red-700">
                    {errorMessage}
                  </p>

                </div>

              </div>

              <button
                type="button"
                onClick={refresh}
                disabled={isBusy}
                className={[
                  "inline-flex shrink-0",
                  "items-center justify-center gap-2",
                  "rounded-xl border border-red-200",
                  "bg-white px-4 py-2.5",
                  "text-sm font-semibold text-red-700",
                  "hover:bg-red-100",
                  "disabled:opacity-50",
                  "focus-visible:outline-2",
                  "focus-visible:outline-offset-2",
                  "focus-visible:outline-red-600",
                ].join(" ")}
              >
                <RefreshCw
                  size={16}
                  aria-hidden="true"
                />

                {tContests("actions.retry")}
              </button>

            </div>
          )}


          {/* =============================================
              INITIAL LOADING
          ============================================= */}

          {loading && (
            <div role="status">

              <span className="sr-only">
                {t("states.loading")}
              </span>

              <div className={GRID_CLASS_NAME}>
                {Array.from(
                  {length: SKELETON_COUNT},
                  (_, index) => (
                    <ParticipationCardSkeleton
                      key={index}
                    />
                  ),
                )}
              </div>

            </div>
          )}


          {/* =============================================
              EMPTY HISTORY
          ============================================= */}

          {!loading &&
            !error &&
            isEmpty && (
              <div
                className={[
                  "flex min-h-80 flex-col",
                  "items-center justify-center",
                  "rounded-3xl border border-dashed",
                  "border-[#007D36]/20",
                  "bg-white p-6 text-center",
                  "sm:p-10",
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
                    size={38}
                    strokeWidth={1.5}
                    aria-hidden="true"
                  />
                </div>

                <h2
                  className={[
                    "text-xl font-bold",
                    "text-[#003D24]",
                    "sm:text-2xl",
                  ].join(" ")}
                >
                  {t("empty.title")}
                </h2>

                <p
                  className={[
                    "mt-3 max-w-md",
                    "text-sm leading-relaxed",
                    "text-[#52665B]",
                  ].join(" ")}
                >
                  {t("empty.description")}
                </p>

                <Link
                  href="/contests"
                  className={[
                    PRIMARY_BUTTON_CLASS_NAME,
                    "mt-6",
                  ].join(" ")}
                >
                  {t("actions.browseContests")}

                  <ArrowRight
                    size={17}
                    aria-hidden="true"
                  />
                </Link>

              </div>
            )}


          {/* =============================================
              PARTICIPATION GRID
          ============================================= */}

          {!loading &&
            !error &&
            participations.length > 0 && (
              <>

                {/* DISPLAYED RANGE */}

                <div
                  className={[
                    "flex flex-wrap items-center",
                    "justify-between gap-3",
                  ].join(" ")}
                >

                  <p
                    aria-live="polite"
                    className="text-sm text-[#52665B]"
                  >
                    {t("summary.showing", {
                      from: numberFormatter.format(
                        firstDisplayedItem,
                      ),
                      to: numberFormatter.format(
                        lastDisplayedItem,
                      ),
                      total: numberFormatter.format(
                        totalCount,
                      ),
                    })}
                  </p>

                  <Link
                    href="/contests"
                    className={[
                      "inline-flex items-center gap-1.5",
                      "text-sm font-semibold",
                      "text-[#007D36]",
                      "hover:underline",
                      "focus-visible:outline-2",
                      "focus-visible:outline-offset-2",
                      "focus-visible:outline-[#007D36]",
                    ].join(" ")}
                  >
                    {t("actions.browseContests")}

                    <ArrowRight
                      size={16}
                      aria-hidden="true"
                    />
                  </Link>

                </div>


                {/* CARDS */}

                <div className={GRID_CLASS_NAME}>
                  {participations.map(
                    (participation) => (
                      <ParticipationCard
                        key={participation.id}
                        participation={participation}
                      />
                    ),
                  )}
                </div>

              </>
            )}


          {/* =============================================
              PAGINATION
          ============================================= */}

          {!loading &&
            !error &&
            totalPages > 1 && (
              <nav
                aria-label={t("pagination.label")}
                className="space-y-4 pt-4"
              >

                {/* PAGE INFORMATION */}

                <p
                  className={[
                    "text-center text-sm",
                    "text-[#52665B]",
                  ].join(" ")}
                >
                  {t("pagination.pageOf", {
                    page: numberFormatter.format(page),
                    total: numberFormatter.format(
                      totalPages,
                    ),
                  })}
                </p>


                <div
                  className={[
                    "flex flex-wrap items-center",
                    "justify-center gap-2",
                  ].join(" ")}
                >

                  {/* PREVIOUS PAGE */}

                  <button
                    type="button"
                    onClick={handlePreviousPage}
                    disabled={
                      !hasPreviousPage ||
                      isBusy
                    }
                    aria-label={tContests("list.previous")}
                    title={tContests("list.previous")}
                    className={[
                      PAGINATION_BUTTON_CLASS_NAME,
                      "border-[#007D36]/20",
                      "bg-white text-[#007D36]",
                      "hover:bg-[#F3FAF6]",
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
                          handleGoToPage(pageNumber)
                        }
                        disabled={isBusy}
                        aria-current={
                          pageNumber === page
                            ? "page"
                            : undefined
                        }
                        aria-label={t("pagination.goToPage", {
                          page: numberFormatter.format(
                            pageNumber,
                          ),
                        })}
                        className={[
                          PAGINATION_BUTTON_CLASS_NAME,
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
                    onClick={handleNextPage}
                    disabled={
                      !hasNextPage ||
                      isBusy
                    }
                    aria-label={tContests("list.next")}
                    title={tContests("list.next")}
                    className={[
                      PAGINATION_BUTTON_CLASS_NAME,
                      "border-[#007D36]/20",
                      "bg-white text-[#007D36]",
                      "hover:bg-[#F3FAF6]",
                    ].join(" ")}
                  >
                    <ChevronRight
                      size={20}
                      aria-hidden="true"
                    />
                  </button>

                </div>

              </nav>
            )}

        </>
      )}

    </section>
  );
}