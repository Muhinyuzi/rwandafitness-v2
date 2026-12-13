"use client";

import {
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle,
  ClipboardCheck,
  Clock,
  LoaderCircle,
  RefreshCw,
  Trophy,
} from "lucide-react";

import {useTranslations} from "next-intl";
import {Link} from "@/i18n/navigation";
import {getAuthToken} from "@/lib/api-client";

import type {
  ContestDetail,
  ContestLanguage,
} from "../types/contest.types";

import {useContest} from "../hooks/useContest";
import {useParticipation} from "../hooks/useParticipation";

import type {
  QuizSubmissionOutcome,
} from "../hooks/useQuiz";

import {isValidQuiz} from "../utils/quiz.utils";
import {useQuizIdentity} from "../hooks/useQuizIdentity";
import {
  clearQuizDraft,
  createGuestDraftOwner,
  isValidGuestDraftId,
  transferGuestQuizDraft,
  type QuizDraftOwner,
} from "../utils/quiz-draft.utils";

import QuizForm from "./QuizForm";

// =========================================================
// TYPES
// =========================================================

interface ContestParticipationProps {
  slug: string;
  language: ContestLanguage;
}

interface ParticipationSessionProps
  extends ContestParticipationProps {
  sessionToken: string | null;
}

// =========================================================
// STYLES
// =========================================================

const PRIMARY_BUTTON = `
  inline-flex min-h-12
  items-center justify-center gap-2
  rounded-xl bg-[#007D36]
  px-5 py-3
  text-sm font-bold text-white
  transition-colors
  hover:bg-[#075C38]
  focus-visible:outline-none
  focus-visible:ring-2
  focus-visible:ring-[#007D36]
  focus-visible:ring-offset-2
  disabled:cursor-not-allowed
  disabled:opacity-50
`;

const SECONDARY_BUTTON = `
  inline-flex min-h-12
  items-center justify-center gap-2
  rounded-xl border
  border-[#DCE9E0]
  bg-white px-5 py-3
  text-sm font-semibold
  text-[#007D36]
  transition-colors
  hover:border-[#007D36]
  hover:bg-[#F3FAF6]
  focus-visible:outline-none
  focus-visible:ring-2
  focus-visible:ring-[#007D36]
  focus-visible:ring-offset-2
  disabled:cursor-not-allowed
  disabled:opacity-50
`;

const PANEL = `
  min-w-0 rounded-2xl
  border border-[#DCE9E0]
  bg-white p-6 text-center
  shadow-sm sm:p-10
`;

const ICON_CONTAINER = `
  mx-auto flex h-16 w-16
  items-center justify-center
  rounded-2xl bg-[#E1F5E8]
  text-[#007D36]
`;

const PANEL_TITLE = `
  mt-5 text-xl font-extrabold
  text-[#003D24] sm:text-2xl
`;

const PANEL_DESCRIPTION = `
  mx-auto mt-3 max-w-lg
  text-sm leading-relaxed
  text-[#52665B] sm:text-base
`;

const WARNING_PANEL = `
  rounded-xl border
  border-[#FFD21A]/40
  bg-[#FFD21A]/10 p-4
  text-sm text-[#785800]
`;

// =========================================================
// AUTHENTICATION SUBSCRIPTION
// =========================================================

function subscribeToAuth(
  callback: () => void,
): () => void {
  window.addEventListener(
    "auth-changed",
    callback,
  );

  window.addEventListener(
    "storage",
    callback,
  );

  window.addEventListener(
    "focus",
    callback,
  );

  return () => {
    window.removeEventListener(
      "auth-changed",
      callback,
    );

    window.removeEventListener(
      "storage",
      callback,
    );

    window.removeEventListener(
      "focus",
      callback,
    );
  };
}

function getServerAuthSnapshot(): undefined {
  return undefined;
}

// =========================================================
// LOADING PANEL
// =========================================================

function ParticipationLoading({
  message,
}: {
  message: string;
}) {
  return (
    <section
      role="status"
      aria-busy="true"
      className={PANEL}
    >
      <div className={ICON_CONTAINER}>
        <LoaderCircle
          size={32}
          className="
            animate-spin
            motion-reduce:animate-none
          "
          aria-hidden="true"
        />
      </div>

      <p className={PANEL_DESCRIPTION}>
        {message}
      </p>
    </section>
  );
}

// =========================================================
// PARTICIPATION SESSION
// =========================================================

function ParticipationSession({
  slug,
  language,
  sessionToken,
}: ParticipationSessionProps) {
  const t = useTranslations("Contests");

  // =======================================================
  // ROUTES
  // =======================================================

  const contestHref =
    `/contests/${encodeURIComponent(slug)}`;

  const resultsHref =
    `${contestHref}/results`;

  // =======================================================
  // CONTEST
  // =======================================================

  const {
    contest,
    loading: contestLoading,
    refreshing: contestRefreshing,
    error: contestError,
    notFound,
    displayStatus,
    canParticipate,
    refresh: refreshContest,
  } = useContest({
    slug,
    language,
  });

  // =======================================================
  // PERSONAL PARTICIPATION
  //
  // Only authenticated users require a personal
  // participation check.
  // =======================================================

  const {
    authReady,
    isAuthenticated,
    loading: participationLoading,
    refreshing: participationRefreshing,
    checked,
    hasParticipated,
    participation,
    error: participationError,
    authenticationRequired,
    refresh: refreshParticipation,
  } = useParticipation({
    slug,
    language,
    enabled:
      Boolean(sessionToken) &&
      contest !== null &&
      !notFound,
  });

  // =======================================================
  // QUIZ SNAPSHOT
  // =======================================================

  const [
    authorizedContest,
    setAuthorizedContest,
  ] = useState<ContestDetail | null>(null);

  const [
    submissionOutcome,
    setSubmissionOutcome,
  ] = useState<QuizSubmissionOutcome | null>(
    null,
  );

  const confirmationTitleRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (!submissionOutcome) return;

    const frame = window.requestAnimationFrame(() => {
      confirmationTitleRef.current?.focus({preventScroll: true});
      window.scrollTo({top: 0, left: 0, behavior: "instant"});
    });

    return () => window.cancelAnimationFrame(frame);
  }, [submissionOutcome]);

  // =======================================================
  // AUTHENTICATION STATE
  // =======================================================

  const quizIdentity = useQuizIdentity({sessionToken});
  const isGuest = quizIdentity.isGuest;
  const [guestOwner, setGuestOwner] = useState<QuizDraftOwner | null>(null);
  const [incomingDraft, setIncomingDraft] = useState<string | null>(null);
  const [draftContextReady, setDraftContextReady] = useState(false);
  const [transferError, setTransferError] = useState(false);
  const [draftConflict, setDraftConflict] = useState(false);
  const [confirmReplacement, setConfirmReplacement] = useState(false);

  useEffect(() => {
    const candidate = new URLSearchParams(window.location.search).get("draft");
    const incoming = isValidGuestDraftId(candidate) ? candidate : null;
    setIncomingDraft(incoming);
    if (sessionToken === null) {
      const key = `rf_contest_guest:v2:${language}:${encodeURIComponent(slug)}`;
      let owner: QuizDraftOwner | null = null;
      try {
        const stored = window.sessionStorage.getItem(key);
        owner = incoming ? {type: "guest", draftId: incoming}
          : isValidGuestDraftId(stored) ? {type: "guest", draftId: stored}
          : createGuestDraftOwner();
        if (owner?.type === "guest") {
          window.sessionStorage.setItem(key, owner.draftId);
        }
      } catch {
        owner = owner ?? createGuestDraftOwner();
      }
      setGuestOwner(owner);
    }
    setDraftContextReady(true);
  }, [sessionToken, slug, language]);

  const owner: QuizDraftOwner | null = quizIdentity.userId !== null
    ? {type: "user", userId: quizIdentity.userId}
    : isGuest ? guestOwner : null;


  const participationVerified =
    quizIdentity.isAuthenticated && isAuthenticated && !authenticationRequired &&
    checked &&
    hasParticipated === false &&
    !participationError &&
    !participationLoading &&
    !participationRefreshing;

  const alreadyParticipated =
    checked &&
    hasParticipated === true;

  useEffect(() => {
    if (alreadyParticipated && quizIdentity.userId !== null && sessionToken &&
        getAuthToken() === sessionToken) {
      clearQuizDraft(slug, language, {type: "user", userId: quizIdentity.userId});
    }
  }, [alreadyParticipated, sessionToken, slug, language, quizIdentity.userId]);

  // =======================================================
  // CONTEST VALIDATION
  // =======================================================

  const hasRules =
    Boolean(contest?.rules.trim());

  const hasValidQuestions =
    contest !== null &&
    isValidQuiz(contest.questions);

  const contestAvailable =
    contest !== null &&
    !contestLoading &&
    !contestRefreshing &&
    !contestError &&
    canParticipate &&
    hasRules &&
    hasValidQuestions;

  const transferPending = Boolean(incomingDraft && owner?.type === "user");

  function finishTransfer(restore: boolean, overwrite = false) {
    if (!incomingDraft || owner?.type !== "user" || !contest ||
        !contestAvailable || !participationVerified || getAuthToken() !== sessionToken) return;
    if (overwrite && (!draftConflict || !confirmReplacement)) return;
    setTransferError(false);
    if (restore) {
      const result = transferGuestQuizDraft({
        slug, language, questions: contest.questions, rules: contest.rules,
        guestDraftId: incomingDraft, userId: owner.userId,
        overwriteExisting: overwrite,
      });
      if (result.status === "conflict") {
        setDraftConflict(true);
        setConfirmReplacement(false);
        return;
      }
      if (result.status !== "transferred") {
        setConfirmReplacement(false);
        setTransferError(true);
        return;
      }
    }
    const url = new URL(window.location.href);
    url.searchParams.delete("draft");
    window.history.replaceState(window.history.state, "", url.toString());
    setIncomingDraft(null);
    setTransferError(false);
    setDraftConflict(false);
    setConfirmReplacement(false);
  }

  // =======================================================
  // PUBLIC QUIZ ACCESS
  //
  // Guests may answer questions without authentication.
  // Authenticated users must not have participated already.
  // =======================================================

  const canAuthorizeQuiz =
    authReady && quizIdentity.isReady && draftContextReady && owner !== null && !transferPending &&
    contestAvailable &&
    !alreadyParticipated &&
    (
      isGuest ||
      participationVerified
    );

  // =======================================================
  // PRESERVE QUIZ SNAPSHOT
  // =======================================================

  useEffect(() => {
    if (
      !canAuthorizeQuiz ||
      !contest ||
      getAuthToken() !== sessionToken
    ) {
      return;
    }

    setAuthorizedContest(
      (previous) => previous ?? contest,
    );

  }, [
    canAuthorizeQuiz,
    contest,
    sessionToken,
  ]);

  // =======================================================
  // CONTENT CONSISTENCY
  // =======================================================

  const rulesChanged =
    authorizedContest !== null &&
    contest !== null &&
    authorizedContest.rules !== contest.rules;

  const questionsChanged =
    authorizedContest !== null &&
    contest !== null &&
    contest.is_open &&
    JSON.stringify(
      authorizedContest.questions,
    ) !== JSON.stringify(
      contest.questions,
    );

  // =======================================================
  // LIVE QUIZ AVAILABILITY
  //
  // This flag controls quiz interaction.
  // It does not grant permission to submit anonymously.
  // =======================================================

  const quizEnabled =
    authReady && quizIdentity.isReady && draftContextReady && owner !== null && !transferPending &&
    contestAvailable &&
    authorizedContest !== null &&
    !rulesChanged &&
    !questionsChanged &&
    !alreadyParticipated &&
    (
      isGuest ||
      participationVerified
    );

  // =======================================================
  // SUBMISSION CALLBACK
  // =======================================================

  function handleSubmitted(
    outcome: QuizSubmissionOutcome,
  ) {
    if (
      !sessionToken ||
      getAuthToken() !== sessionToken
    ) {
      return;
    }

    const submittedSlug =
      outcome.type === "submitted"
        ? outcome.result.contest_slug
        : outcome.participation.contest_slug;

    if (submittedSlug !== slug) {
      return;
    }

    setSubmissionOutcome(outcome);
  }

  // =======================================================
  // RETRY
  // =======================================================

  function handleRetry() {
    refreshContest();
    quizIdentity.refresh();

    if (sessionToken) {
      refreshParticipation();
    }
  }

  if (quizIdentity.isLoading || !draftContextReady) {
    return <ParticipationLoading message={t("states.loadingParticipation")} />;
  }

  if (quizIdentity.error || !owner) {
    return <section className={PANEL}>
      <p role="alert">{t("errors.loadFailed")}</p>
      <button type="button" className={PRIMARY_BUTTON} onClick={handleRetry}>{t("actions.retry")}</button>
    </section>;
  }

  if (transferPending && contestAvailable && participationVerified && !alreadyParticipated) {
    return (
      <section className={PANEL}>
        <h1 className={PANEL_TITLE}>
          {t(draftConflict ? "draft.conflictTitle" : "draft.restoreTitle")}
        </h1>
        <p className={PANEL_DESCRIPTION}>
          {t(draftConflict ? "draft.conflictDescription" : "draft.restoreDescription")}
        </p>
        {transferError && (
          <p role="alert" className={`mt-4 ${WARNING_PANEL}`}>
            {t("draft.transferFailed")}
          </p>
        )}
        {confirmReplacement ? (
          <div className="mt-6 space-y-4">
            <p role="alert" className={WARNING_PANEL}>
              {t("draft.replaceWarning")}
            </p>
            <div className="flex flex-wrap justify-center gap-3">
              <button type="button" className={SECONDARY_BUTTON}
                onClick={() => setConfirmReplacement(false)}>
                {t("draft.cancelReplacement")}
              </button>
              <button type="button" className={PRIMARY_BUTTON}
                onClick={() => finishTransfer(true, true)}>
                {t("draft.confirmReplacement")}
              </button>
            </div>
          </div>
        ) : (
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <button type="button" className={draftConflict ? PRIMARY_BUTTON : SECONDARY_BUTTON}
              onClick={() => finishTransfer(false)}>
              {t("draft.continueWithAccount")}
            </button>
            <button type="button" className={draftConflict ? SECONDARY_BUTTON : PRIMARY_BUTTON}
              onClick={() => draftConflict ? setConfirmReplacement(true) : finishTransfer(true)}>
              {t(draftConflict ? "draft.replaceWithGuest" : "draft.restore")}
            </button>
          </div>
        )}
      </section>
    );
  }

  // =======================================================
  // SUCCESS PANEL
  // =======================================================

  if (submissionOutcome) {
    const participationId =
      submissionOutcome.type === "submitted"
        ? submissionOutcome.result.id
        : submissionOutcome.participation.id;

    return (
      <div className="space-y-5">

        <Link
          href={contestHref}
          className={SECONDARY_BUTTON}
        >
          <ArrowLeft
            size={18}
            aria-hidden="true"
          />

          {t("actions.backToContest")}
        </Link>

        <section
          role="status"
          className={PANEL}
        >
          <div
            className="
              mx-auto flex h-20 w-20
              items-center justify-center
              rounded-full bg-[#E1F5E8]
              text-[#007D36]
            "
          >
            <CheckCircle
              size={42}
              aria-hidden="true"
            />
          </div>

          <h1
            ref={confirmationTitleRef}
            tabIndex={-1}
            className={PANEL_TITLE}
          >
            {t("confirmation.title")}
          </h1>

          <p className={PANEL_DESCRIPTION}>
            {t("confirmation.description")}
          </p>

          <div
            className="
              mx-auto mt-6 max-w-md
              rounded-xl border
              border-[#DCE9E0]
              bg-[#F3FAF6] p-4
            "
          >
            <p
              className="
                text-sm font-semibold
                text-[#003D24]
              "
            >
              {t("confirmation.reference", {
                id: participationId,
              })}
            </p>

            <p
              className="
                mt-2 text-sm
                text-[#52665B]
              "
            >
              {t("confirmation.resultsPending")}
            </p>
          </div>

          <Link
            href="/contests"
            className={`
              ${PRIMARY_BUTTON}
              mt-6 w-full sm:w-auto
            `}
          >
            {t("confirmation.browseContests")}

            <ArrowRight
              size={18}
              aria-hidden="true"
            />
          </Link>

        </section>
      </div>
    );
  }

  // =======================================================
  // PRESERVE MOUNTED QUIZ
  // =======================================================

  if (authorizedContest) {
    const quizContest: ContestDetail = {
      ...authorizedContest,

      status:
        contest?.status ??
        authorizedContest.status,

      is_open:
        contest?.is_open ?? false,

      starts_at:
        contest?.starts_at ??
        authorizedContest.starts_at,

      ends_at:
        contest?.ends_at ??
        authorizedContest.ends_at,

      draw_at:
        contest
          ? contest.draw_at
          : authorizedContest.draw_at,
    };

    return (
      <div className="min-w-0 space-y-5">

        <Link
          href={contestHref}
          className={SECONDARY_BUTTON}
        >
          <ArrowLeft
            size={18}
            aria-hidden="true"
          />

          {t("actions.backToContest")}
        </Link>

        {/* BACKGROUND REFRESH */}

        {(contestRefreshing ||
          participationRefreshing) && (
          <div
            role="status"
            className="
              flex items-center gap-3
              rounded-xl border
              border-[#DCE9E0]
              bg-white p-4
              text-sm text-[#52665B]
            "
          >
            <LoaderCircle
              size={20}
              className="
                shrink-0 animate-spin
                motion-reduce:animate-none
                text-[#007D36]
              "
              aria-hidden="true"
            />

            {t("states.loading")}
          </div>
        )}

        {/* BACKGROUND ERRORS */}

        {(contestError ||
          (
            participationError &&
            !authenticationRequired
          )) && (
          <div
            role="alert"
            className={WARNING_PANEL}
          >
            <div className="flex items-start gap-3">

              <AlertCircle
                size={23}
                className="shrink-0"
                aria-hidden="true"
              />

              <p>
                {t("errors.loadFailed")}
              </p>

            </div>

            <button
              type="button"
              onClick={handleRetry}
              className={`
                ${SECONDARY_BUTTON}
                mt-3
              `}
            >
              <RefreshCw
                size={17}
                aria-hidden="true"
              />

              {t("actions.retry")}
            </button>
          </div>
        )}

        {/* CONTENT CHANGED */}

        {(rulesChanged || questionsChanged) && (
          <div
            role="alert"
            className={WARNING_PANEL}
          >
            <p>
              {rulesChanged
                ? t("quiz.rulesChanged")
                : t("quiz.questionsChanged")}
            </p>

            <button
              type="button"
              onClick={() =>
                window.location.reload()
              }
              className={`
                ${SECONDARY_BUTTON}
                mt-3
              `}
            >
              <RefreshCw
                size={17}
                aria-hidden="true"
              />

              {t("actions.refresh")}
            </button>
          </div>
        )}

        {/* CONTEST CLOSED */}

        {!canParticipate &&
          !contestError &&
          !contestRefreshing && (
            <div
              role="status"
              className={WARNING_PANEL}
            >
              <div className="flex items-center gap-3">

                <Clock
                  size={21}
                  className="shrink-0"
                  aria-hidden="true"
                />

                {t("detail.notOpen")}

              </div>
            </div>
          )}

        {/* PARTICIPATION DETECTED ELSEWHERE */}

        {alreadyParticipated && (
          <div
            role="status"
            className="
              rounded-xl border
              border-[#B6DEC5]
              bg-[#E1F5E8] p-4
            "
          >
            <p
              className="
                text-sm font-semibold
                text-[#007D36]
              "
            >
              {t("detail.alreadyParticipated")}
            </p>
          </div>
        )}

        {/* QUIZ REMAINS MOUNTED */}

        <QuizForm
          owner={owner}
          sessionToken={sessionToken}
          contest={quizContest}
          language={language}
          enabled={quizEnabled}
          isGuest={isGuest}
          submissionEnabled={quizEnabled && !isGuest && participationVerified}
          onSubmitted={handleSubmitted}
        />

      </div>
    );
  }

  // =======================================================
  // INITIAL LOADING
  // =======================================================

  if (contestLoading || !authReady) {
    return (
      <ParticipationLoading
        message={t("states.loadingContest")}
      />
    );
  }

  // =======================================================
  // CONTEST NOT FOUND
  // =======================================================

  if (notFound) {
    return (
      <section className={PANEL}>

        <div className={ICON_CONTAINER}>
          <AlertCircle
            size={32}
            aria-hidden="true"
          />
        </div>

        <h1 className={PANEL_TITLE}>
          {t("states.notFound")}
        </h1>

        <p className={PANEL_DESCRIPTION}>
          {t("errors.contest_not_found")}
        </p>

        <Link
          href="/contests"
          className={`
            ${PRIMARY_BUTTON}
            mt-6
          `}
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
  // CONTEST LOAD ERROR
  // =======================================================

  if (contestError || !contest) {
    return (
      <section className={PANEL}>

        <div className={ICON_CONTAINER}>
          <AlertCircle
            size={32}
            aria-hidden="true"
          />
        </div>

        <h1 className={PANEL_TITLE}>
          {t("states.unavailable")}
        </h1>

        <p className={PANEL_DESCRIPTION}>
          {t("errors.loadFailed")}
        </p>

        <button
          type="button"
          onClick={refreshContest}
          className={`
            ${PRIMARY_BUTTON}
            mt-6
          `}
        >
          <RefreshCw
            size={18}
            aria-hidden="true"
          />

          {t("actions.retry")}
        </button>

      </section>
    );
  }

  // =======================================================
  // PARTICIPATION CHECK
  //
  // Guests do not need this API verification.
  // =======================================================

  if (
    contestRefreshing ||
    (
      !isGuest &&
      (
        participationLoading ||
        participationRefreshing
      )
    )
  ) {
    return (
      <ParticipationLoading
        message={t("states.loadingParticipation")}
      />
    );
  }

  // =======================================================
  // ALREADY PARTICIPATED
  // =======================================================

  if (
    alreadyParticipated &&
    participation
  ) {
    return (
      <section className={PANEL}>

        <div className={ICON_CONTAINER}>
          <ClipboardCheck
            size={34}
            aria-hidden="true"
          />
        </div>

        <h1 className={PANEL_TITLE}>
          {t("detail.alreadyParticipated")}
        </h1>

        <p
          className="
            mt-3 text-lg font-semibold
            text-[#007D36]
          "
        >
          {contest.title}
        </p>

        <p className={PANEL_DESCRIPTION}>
          {t("quiz.alreadySubmittedDescription")}
        </p>

        <div
          className="
            mx-auto mt-6 max-w-md
            rounded-xl border
            border-[#B6DEC5]
            bg-[#E1F5E8] p-4
          "
        >
          <div
            className="
              flex items-center
              justify-center gap-2
              text-[#007D36]
            "
          >
            <CheckCircle
              size={20}
              aria-hidden="true"
            />

            <p className="text-sm font-semibold">
              {t("confirmation.reference", {
                id: participation.id,
              })}
            </p>
          </div>

          {!participation.results_available && (
            <p
              className="
                mt-2 text-sm
                text-[#52665B]
              "
            >
              {t("confirmation.resultsPending")}
            </p>
          )}
        </div>

        <div
          className="
            mx-auto mt-6 flex max-w-md
            flex-col gap-3
          "
        >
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
            </Link>
          ) : (
            <Link
              href={contestHref}
              className={PRIMARY_BUTTON}
            >
              {t("actions.backToContest")}

              <ArrowRight
                size={18}
                aria-hidden="true"
              />
            </Link>
          )}

          <Link
            href="/contests"
            className={SECONDARY_BUTTON}
          >
            {t("actions.backToContests")}
          </Link>
        </div>

      </section>
    );
  }

  // =======================================================
  // CONTEST NOT OPEN
  // =======================================================

  if (!canParticipate) {
    return (
      <section className={PANEL}>

        <div className={ICON_CONTAINER}>
          <Clock
            size={32}
            aria-hidden="true"
          />
        </div>

        <h1 className={PANEL_TITLE}>
          {displayStatus === "upcoming"
            ? t("detail.notStarted")
            : t("detail.notOpen")}
        </h1>

        <p
          className="
            mt-3 text-lg font-semibold
            text-[#007D36]
          "
        >
          {contest.title}
        </p>

        <Link
          href={contestHref}
          className={`
            ${PRIMARY_BUTTON}
            mt-6
          `}
        >
          <ArrowLeft
            size={18}
            aria-hidden="true"
          />

          {t("actions.backToContest")}
        </Link>

      </section>
    );
  }

  // =======================================================
  // INVALID QUIZ OR MISSING RULES
  // =======================================================

  if (!hasRules || !hasValidQuestions) {
    return (
      <section className={PANEL}>

        <div className={ICON_CONTAINER}>
          <AlertCircle
            size={32}
            aria-hidden="true"
          />
        </div>

        <h1 className={PANEL_TITLE}>
          {t("states.unavailable")}
        </h1>

        <p className={PANEL_DESCRIPTION}>
          {!hasRules
            ? t("rules.submissionBlocked")
            : t("quiz.invalidQuiz")}
        </p>

        <button
          type="button"
          onClick={handleRetry}
          className={`
            ${PRIMARY_BUTTON}
            mt-6
          `}
        >
          <RefreshCw
            size={18}
            aria-hidden="true"
          />

          {t("actions.retry")}
        </button>

      </section>
    );
  }

  // =======================================================
  // AUTHENTICATED PARTICIPATION CHECK ERROR
  // =======================================================

  if (
    !isGuest &&
    !participationVerified
  ) {
    return (
      <section className={PANEL}>

        <div className={ICON_CONTAINER}>
          <AlertCircle
            size={32}
            aria-hidden="true"
          />
        </div>

        <h1 className={PANEL_TITLE}>
          {t("states.unavailable")}
        </h1>

        <p className={PANEL_DESCRIPTION}>
          {t("errors.loadFailed")}
        </p>

        <button
          type="button"
          onClick={refreshParticipation}
          className={`
            ${PRIMARY_BUTTON}
            mt-6
          `}
        >
          <RefreshCw
            size={18}
            aria-hidden="true"
          />

          {t("actions.retry")}
        </button>

      </section>
    );
  }

  // =======================================================
  // WAIT FOR QUIZ SNAPSHOT
  // =======================================================

  return (
    <ParticipationLoading
      message={t("states.loadingContest")}
    />
  );
}

// =========================================================
// ROOT COMPONENT
// =========================================================

export default function ContestParticipation({
  slug,
  language,
}: ContestParticipationProps) {
  const t = useTranslations("Contests");

  const token = useSyncExternalStore<
    string | null | undefined
  >(
    subscribeToAuth,
    getAuthToken,
    getServerAuthSnapshot,
  );

  const normalizedSlug = slug.trim();

  // Reset the session subtree when credentials change,
  // without putting credentials into a React key.
  const [sessionIdentity, setSessionIdentity] = useState({
    token,
    generation: 0,
  });

  if (sessionIdentity.token !== token) {
    setSessionIdentity({
      token,
      generation: sessionIdentity.generation + 1,
    });
  }

  if (token === undefined) {
    return (
      <ParticipationLoading
        message={t("states.loadingParticipation")}
      />
    );
  }

  return (
    <div className="mx-auto max-w-4xl">

      <div className="mb-6 flex items-center gap-3">

        <div
          className="
            flex h-11 w-11 shrink-0
            items-center justify-center
            rounded-xl bg-[#E1F5E8]
            text-[#007D36]
          "
        >
          <Trophy
            size={24}
            aria-hidden="true"
          />
        </div>

        <div className="min-w-0">

          <p
            className="
              text-xs font-bold
              uppercase tracking-wider
              text-[#007D36]
            "
          >
            RwandaFitness
          </p>

          <p
            className="
              text-lg font-extrabold
              text-[#003D24]
            "
          >
            {t("quiz.title")}
          </p>

        </div>
      </div>

      <ParticipationSession
        key={JSON.stringify([
          language,
          normalizedSlug,
          sessionIdentity.generation,
        ])}
        slug={normalizedSlug}
        language={language}
        sessionToken={token}
      />

    </div>
  );
}