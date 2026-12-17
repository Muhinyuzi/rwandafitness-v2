// features/contests/components/ContestParticipationActions.tsx

"use client";

import {
  AlertCircle,
  ArrowRight,
  CircleCheck,
  ClipboardList,
  Clock,
  FileText,
  Info,
  LoaderCircle,
  RefreshCw,
  Trophy,
} from "lucide-react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import {Link} from "@/i18n/navigation";

import type {
  ContestDetail,
  ContestLanguage,
} from "../types/contest.types";

import type {
  ContestDisplayStatus,
} from "../constants/contest.constants";

import {
  useParticipation,
} from "../hooks/useParticipation";

// =========================================================
// TYPES
// =========================================================

interface ContestParticipationActionsProps {
  contest: ContestDetail;

  displayStatus: ContestDisplayStatus;

  canParticipate: boolean;

  className?: string;
}

// =========================================================
// STYLES
// =========================================================

const PRIMARY_BUTTON = [
  "inline-flex w-full items-center",
  "justify-center gap-2",
  "rounded-xl bg-[#007D36]",
  "px-5 py-3.5",
  "text-sm font-bold text-white",
  "transition-colors hover:bg-[#003D24]",
  "focus-visible:outline-2",
  "focus-visible:outline-offset-2",
  "focus-visible:outline-[#007D36]",
].join(" ");

const SECONDARY_BUTTON = [
  "inline-flex w-full items-center",
  "justify-center gap-2",
  "rounded-xl border",
  "border-[#007D36]/20",
  "bg-white px-5 py-3.5",
  "text-sm font-semibold",
  "text-[#007D36]",
  "transition-colors hover:bg-[#F3FAF6]",
  "focus-visible:outline-2",
  "focus-visible:outline-offset-2",
  "focus-visible:outline-[#007D36]",
].join(" ");

const NOTICE_CLASS = [
  "flex items-start gap-3",
  "rounded-xl bg-[#F3FAF6]",
  "p-4 text-sm",
  "leading-relaxed text-[#52665B]",
].join(" ");

// =========================================================
// COMPONENT
// =========================================================

export default function ContestParticipationActions({
  contest,
  displayStatus,
  canParticipate,
  className = "",
}: ContestParticipationActionsProps) {
  const t = useTranslations("Contests");

  const locale = useLocale();

  const language: ContestLanguage =
    locale === "rw" ? "rw" : "en";

  // =======================================================
  // PARTICIPATION STATUS
  // =======================================================

  const {
    authReady,
    loading,
    refreshing,
    checked,
    hasParticipated,
    participation,
    error,
    authenticationRequired,
    refresh,
  } = useParticipation({
    slug: contest.slug,
    language,
  });

  // =======================================================
  // ROUTES
  // =======================================================

  const contestHref =
    `/contests/${encodeURIComponent(contest.slug)}`;

  const participateHref =
    `${contestHref}/participate`;

  const resultsHref =
    `${contestHref}/results`;

  // =======================================================
  // CONTEST AVAILABILITY
  // =======================================================

  const hasRules =
    contest.rules.trim().length > 0;

  const isOpen =
    displayStatus === "open" &&
    canParticipate;

  // =======================================================
  // LOADING
  // =======================================================

  if (!authReady || loading || refreshing) {
    return (
      <div
        role="status"
        className={`${NOTICE_CLASS} ${className}`}
      >
        <LoaderCircle
          size={20}
          className={[
            "shrink-0 animate-spin",
            "motion-reduce:animate-none",
            "text-[#007D36]",
          ].join(" ")}
          aria-hidden="true"
        />

        {t("quiz.checkingParticipation")}
      </div>
    );
  }

  // =======================================================
  // ALREADY PARTICIPATED
  // =======================================================

  if (
    checked &&
    hasParticipated === true &&
    participation
  ) {
    return (
      <div className={`space-y-3 ${className}`}>

        <div
          className={[
            "flex items-start gap-3",
            "rounded-xl border",
            "border-[#007D36]/10",
            "bg-[#E1F5E8] p-4",
            "text-sm font-medium",
            "leading-relaxed text-[#003D24]",
          ].join(" ")}
        >
          <CircleCheck
            size={23}
            className="shrink-0 text-[#007D36]"
            aria-hidden="true"
          />

          {t("detail.alreadyParticipated")}
        </div>

        {participation.results_available ? (
          <Link
            href={resultsHref}
            className={PRIMARY_BUTTON}
          >
            <Trophy
              size={20}
              aria-hidden="true"
            />

            {t("actions.viewResults")}

            <ArrowRight
              size={18}
              aria-hidden="true"
            />
          </Link>
        ) : (
          <>
            <div className={NOTICE_CLASS}>
              <Clock
                size={20}
                className="shrink-0 text-[#007D36]"
                aria-hidden="true"
              />

              {t("confirmation.resultsPending")}
            </div>

            <Link
              href="/my-participations"
              className={SECONDARY_BUTTON}
            >
              <ClipboardList
                size={18}
                aria-hidden="true"
              />

              {t("actions.myParticipations")}
            </Link>
          </>
        )}

      </div>
    );
  }

  // =======================================================
  // CONTEST NOT OPEN
  // =======================================================

  if (!isOpen) {
    return (
      <div className={`${NOTICE_CLASS} ${className}`}>
        <Clock
          size={20}
          className="shrink-0 text-[#007D36]"
          aria-hidden="true"
        />

        {displayStatus === "upcoming"
          ? t("detail.notStarted")
          : t("detail.notOpen")}
      </div>
    );
  }

  // =======================================================
  // MISSING RULES
  // =======================================================

  if (!hasRules) {
    return (
      <div
        role="alert"
        className={[
          "flex items-start gap-3",
          "rounded-xl bg-[#FFD21A]/15",
          "p-4 text-sm font-medium",
          "text-[#785800]",
          className,
        ].join(" ")}
      >
        <AlertCircle
          size={21}
          className="shrink-0"
          aria-hidden="true"
        />

        {t("rules.unavailable")}
      </div>
    );
  }

  // =======================================================
  // PUBLIC QUIZ ACCESS
  //
  // Authentication is not required to start the quiz.
  // It will only be required before official submission.
  // =======================================================

  if (authenticationRequired) {
    return (
      <div className={`space-y-3 ${className}`}>

        <div className={NOTICE_CLASS}>
          <Info
            size={20}
            className="shrink-0 text-[#007D36]"
            aria-hidden="true"
          />

          {t("quiz.guestAccessNotice")}
        </div>

        <Link
          href={participateHref}
          className={PRIMARY_BUTTON}
        >
          <ClipboardList
            size={20}
            aria-hidden="true"
          />

          {t("quiz.startQuiz")}

          <ArrowRight
            size={19}
            aria-hidden="true"
          />
        </Link>

        <a
          href="#contest-rules"
          className={SECONDARY_BUTTON}
        >
          <FileText
            size={18}
            aria-hidden="true"
          />

          {t("actions.readRules")}
        </a>

      </div>
    );
  }

  // =======================================================
  // PARTICIPATION API ERROR
  // =======================================================

  if (error) {
    const errorMessage =
      error.isRateLimited
        ? t("errors.rateLimited")
        : error.isForbidden
          ? t("errors.forbidden")
          : error.isServerError
            ? t("errors.server")
            : error.isNetworkError
              ? t("errors.network")
              : t("errors.loadFailed");

    return (
      <div className={`space-y-3 ${className}`}>

        <div
          role="alert"
          className={[
            "flex items-start gap-3",
            "rounded-xl bg-red-50 p-4",
            "text-sm leading-relaxed",
            "text-red-700",
          ].join(" ")}
        >
          <AlertCircle
            size={21}
            className="shrink-0"
            aria-hidden="true"
          />

          {errorMessage}
        </div>

        <button
          type="button"
          onClick={refresh}
          className={SECONDARY_BUTTON}
        >
          <RefreshCw
            size={18}
            aria-hidden="true"
          />

          {t("actions.retry")}
        </button>

      </div>
    );
  }

  // =======================================================
  // AUTHENTICATED PARTICIPATION NOT VERIFIED
  // =======================================================

  if (!checked || hasParticipated !== false) {
    return (
      <div className={`space-y-3 ${className}`}>

        <div className={NOTICE_CLASS}>
          <AlertCircle
            size={20}
            className="shrink-0 text-[#785800]"
            aria-hidden="true"
          />

          {t("states.unavailable")}
        </div>

        <button
          type="button"
          onClick={refresh}
          className={SECONDARY_BUTTON}
        >
          <RefreshCw
            size={18}
            aria-hidden="true"
          />

          {t("actions.checkParticipation")}
        </button>

      </div>
    );
  }

  // =======================================================
  // AUTHENTICATED USER READY TO PARTICIPATE
  // =======================================================

  return (
    <div className={`space-y-3 ${className}`}>

      <Link
        href={participateHref}
        className={PRIMARY_BUTTON}
      >
        <ClipboardList
          size={20}
          aria-hidden="true"
        />

        {t("quiz.startQuiz")}

        <ArrowRight
          size={19}
          aria-hidden="true"
        />
      </Link>

      <a
        href="#contest-rules"
        className={SECONDARY_BUTTON}
      >
        <FileText
          size={18}
          aria-hidden="true"
        />

        {t("actions.readRules")}
      </a>

    </div>
  );
}