// features/contests/components/QuizForm.tsx

"use client";

import {
  useEffect,
  useRef,
  useState,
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
  Send,
  ShieldCheck,
  Trophy,
} from "lucide-react";

import {useTranslations} from "next-intl";
import {useRouter} from "@/i18n/navigation";

import {ApiError, getAuthToken} from "@/lib/api-client";
import {
  buildAuthHref,
  getContestParticipationRedirect,
} from "@/lib/auth-redirect";
import type {QuizDraftOwner} from "../utils/quiz-draft.utils";

import type {
  ContestDetail,
  ContestLanguage,
} from "../types/contest.types";

import {
  useQuiz,
  type QuizSubmissionOutcome,
} from "../hooks/useQuiz";

import {
  canParticipateInContest,
} from "../utils/contest.utils";

import {
  eventService,
} from "../services/event.service";

import QuizProgress from "./QuizProgress";
import QuizQuestion from "./QuizQuestion";
import QuizReview from "./QuizReview";
import QuizRulesAcceptance from "./QuizRulesAcceptance";

// =========================================================
// TYPES
// =========================================================

interface QuizFormProps {
  contest: ContestDetail;
  language: ContestLanguage;
  enabled?: boolean;
  isGuest?: boolean;
  submissionEnabled?: boolean;
  owner: QuizDraftOwner;
  sessionToken: string | null;

  onSubmitted: (
    outcome: QuizSubmissionOutcome,
  ) => void;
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

// =========================================================
// ERROR TRANSLATION
// =========================================================

function getSubmissionErrorKey(
  error: ApiError,
) {
  switch (error.code) {
    case "authentication_required":
      return "errors.authentication_required" as const;

    case "already_participated":
      return "errors.already_participated" as const;

    case "contest_not_found":
      return "errors.contest_not_found" as const;

    case "contest_not_started":
      return "errors.contest_not_started" as const;

    case "contest_ended":
      return "errors.contest_ended" as const;

    case "contest_unavailable":
      return "errors.contest_unavailable" as const;

    case "inactive_account":
      return "errors.forbidden" as const;

    case "invalid_submission":
    case "rules_not_accepted":
    case "unsupported_contest_type":
      return "errors.validation" as const;
  }

  if (error.isUnauthorized) {
    return "errors.unauthorized" as const;
  }

  if (error.isForbidden) {
    return "errors.forbidden" as const;
  }

  if (error.isNotFound) {
    return "errors.contest_not_found" as const;
  }

  if (error.isRateLimited) {
    return "errors.rateLimited" as const;
  }

  if (error.isValidationError) {
    return "errors.validation" as const;
  }

  if (error.isServerError) {
    return "errors.server" as const;
  }

  if (error.isNetworkError) {
    return "errors.network" as const;
  }

  return "errors.submitFailed" as const;
}

// =========================================================
// COMPONENT
// =========================================================

export default function QuizForm({
  contest,
  language,
  enabled = true,
  isGuest = false,
  submissionEnabled = false,
  owner,
  sessionToken,
  onSubmitted,
}: QuizFormProps) {
  const t = useTranslations("Contests");
  const router = useRouter();
  const [draftSaveFailed, setDraftSaveFailed] = useState(false);

  // =======================================================
  // LOCAL STATE
  // =======================================================

  const [now, setNow] =
    useState(() => Date.now());

  const [started, setStarted] =
    useState(false);

  const [
    confirmationOpen,
    setConfirmationOpen,
  ] = useState(false);

  const startTrackedRef = useRef(false);

  const confirmationDialogRef =
    useRef<HTMLDialogElement>(null);

  const contentRef =
    useRef<HTMLDivElement>(null);

  const deliveredOutcomeRef =
    useRef(false);

  // =======================================================
  // CONTEST AVAILABILITY
  // =======================================================

  const hasRules =
    contest.rules.trim().length > 0;

  const isContestOpen =
    canParticipateInContest(
      contest,
      now,
    );

  const participationEnabled =
    enabled &&
    isContestOpen &&
    hasRules;

  // =======================================================
  // QUIZ HOOK
  // =======================================================

  const quiz = useQuiz({
    slug: contest.slug,
    questions: contest.questions,
    language,
    rules: contest.rules,
    enabled: participationEnabled,
    submissionEnabled: submissionEnabled && !isGuest,
    owner,
    sessionToken,
  });

  const quizStarted = started || quiz.draftRestored;

  const canAuthenticate =
    isGuest && owner.type === "guest" &&
    sessionToken === null && participationEnabled &&
    quiz.canReview && quiz.step === "review";

  const canStart =
    participationEnabled &&
    quiz.isValid &&
    !quiz.isLocked;

  const canConfirmSubmission =
    participationEnabled &&
    quiz.canSubmit &&
    !quiz.isBusy;

  // =======================================================
  // LIVE CLOCK
  // =======================================================

  useEffect(() => {
    const timer = window.setInterval(
      () => setNow(Date.now()),
      1000,
    );

    return () => {
      window.clearInterval(timer);
    };
  }, []);

  // =======================================================
  // CONFIRMATION DIALOG
  // =======================================================

  useEffect(() => {
    const dialog =
      confirmationDialogRef.current;

    if (!dialog) {
      return;
    }

    if (
      confirmationOpen &&
      canConfirmSubmission
    ) {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [
    confirmationOpen,
    canConfirmSubmission,
  ]);

  // =======================================================
  // SUCCESS NOTIFICATION
  // =======================================================

  useEffect(() => {
    if (
      quiz.submissionStatus !== "success" ||
      !quiz.submissionOutcome ||
      deliveredOutcomeRef.current
    ) {
      return;
    }

    deliveredOutcomeRef.current = true;

    onSubmitted(
      quiz.submissionOutcome,
    );
  }, [
    quiz.submissionStatus,
    quiz.submissionOutcome,
    onSubmitted,
  ]);

  // =======================================================
  // CONTENT NAVIGATION
  // =======================================================

  useEffect(() => {
    if (!quizStarted) {
      return;
    }

    contentRef.current?.scrollIntoView({
      behavior: "instant",
      block: "start",
    });

    contentRef.current?.focus({
      preventScroll: true,
    });
  }, [
    quizStarted,
    quiz.step,
    quiz.currentQuestionIndex,
  ]);

  // =======================================================
  // START QUIZ
  // =======================================================

  function handleStart() {
    if (
      !canStart ||
      !canParticipateInContest(
        contest,
        Date.now(),
      )
    ) {
      setNow(Date.now());
      return;
    }

    setStarted(true);

    if (!startTrackedRef.current) {
      startTrackedRef.current = true;

      void eventService.trackStart(
        contest.slug,
      );
    }
  }

  // =======================================================
  // OPEN CONFIRMATION
  // =======================================================

  function handleAuthentication(destination: "/login" | "/register") {
    if (
      !canAuthenticate ||
      owner.type !== "guest" ||
      getAuthToken() !== sessionToken ||
      !canParticipateInContest(contest, Date.now())
    ) {
      setNow(Date.now());
      return;
    }

    const next = getContestParticipationRedirect(contest.slug);

    if (!next || !quiz.saveDraft()) {
      setDraftSaveFailed(true);
      return;
    }

    setDraftSaveFailed(false);
    router.push(buildAuthHref(destination, next, {
      draft: owner.draftId,
    }));
  }

  function handleOpenConfirmation() {
    if (
      !canConfirmSubmission ||
      !canParticipateInContest(
        contest,
        Date.now(),
      )
    ) {
      setNow(Date.now());
      return;
    }

    setConfirmationOpen(true);
  }

  // =======================================================
  // CONFIRM SUBMISSION
  // =======================================================

  async function handleConfirmSubmission() {
    if (
      !canConfirmSubmission ||
      !hasRules ||
      !quiz.acceptedRules ||
      !canParticipateInContest(
        contest,
        Date.now(),
      )
    ) {
      setConfirmationOpen(false);
      setNow(Date.now());

      return;
    }

    setConfirmationOpen(false);

    await quiz.submit();
  }

  // =======================================================
  // CHECK UNCERTAIN SUBMISSION
  // =======================================================

  async function handleCheckSubmission() {
    if (
      quiz.isBusy ||
      !quiz.submissionUncertain
    ) {
      return;
    }

    await quiz.checkSubmission();
  }

  // =======================================================
  // SUCCESS STATE
  // =======================================================

  if (
    quiz.submissionStatus === "success" &&
    quiz.submissionOutcome
  ) {
    return (
      <section
        role="status"
        className="
          rounded-2xl border
          border-[#B6DEC5]
          bg-white p-8 text-center
          shadow-sm sm:p-12
        "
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

        <h2
          className="
            mt-5 text-2xl font-extrabold
            text-[#003D24]
          "
        >
          {t("confirmation.title")}
        </h2>

        <p
          className="
            mt-3 text-sm leading-relaxed
            text-[#52665B]
            sm:text-base
          "
        >
          {t("confirmation.description")}
        </p>
      </section>
    );
  }

  // =======================================================
  // INITIAL SCREEN
  // =======================================================

  if (!quizStarted) {
    return (
      <section
        className="
          rounded-2xl border
          border-[#DCE9E0]
          bg-white p-6 shadow-sm
          sm:p-10
        "
      >
        <div
          className="
            mx-auto flex h-20 w-20
            items-center justify-center
            rounded-2xl bg-[#E1F5E8]
            text-[#007D36]
          "
        >
          <Trophy
            size={42}
            aria-hidden="true"
          />
        </div>

        <div className="mt-5 text-center">

          <h2
            className="
              text-2xl font-extrabold
              text-[#003D24]
              sm:text-3xl
            "
          >
            {t("quiz.title")}
          </h2>

          <p
            className="
              mt-3 text-lg font-semibold
              text-[#007D36]
            "
          >
            {contest.title}
          </p>

          <p
            className="
              mx-auto mt-3 max-w-xl
              text-sm leading-relaxed
              text-[#52665B]
              sm:text-base
            "
          >
            {t("quiz.startDescription")}
          </p>

        </div>

        {/* QUIZ INFORMATION */}

        <div
          className="
            mt-6 grid gap-3
            sm:grid-cols-2
          "
        >
          <div
            className="
              rounded-xl border
              border-[#DCE9E0]
              bg-[#F3FAF6] p-4
              text-center
            "
          >
            <p
              className="
                text-2xl font-extrabold
                text-[#007D36]
              "
            >
              {quiz.questions.length}
            </p>

            <p className="mt-1 text-sm text-[#52665B]">
              {t("detail.questionsCount")}
            </p>
          </div>

          <div
            className="
              rounded-xl border
              border-[#DCE9E0]
              bg-[#F3FAF6] p-4
              text-center
            "
          >
            <p
              className="
                text-2xl font-extrabold
                text-[#007D36]
              "
            >
              {contest.maximum_score}
            </p>

            <p className="mt-1 text-sm text-[#52665B]">
              {t("detail.maximumScore")}
            </p>
          </div>
        </div>

        {/* START NOTICE */}

        <div
          className="
            mt-6 flex items-start gap-3
            rounded-xl bg-[#E1F5E8] p-4
          "
        >
          <ShieldCheck
            size={23}
            className="shrink-0 text-[#007D36]"
            aria-hidden="true"
          />

          <p
            className="
              text-sm leading-relaxed
              text-[#003D24]
            "
          >
            {t("quiz.singleParticipationNotice")}
          </p>
        </div>

        {/* AVAILABILITY ERRORS */}

        {!isContestOpen && (
          <p
            role="alert"
            className="
              mt-4 rounded-xl
              bg-[#FFD21A]/10 p-4
              text-sm text-[#785800]
            "
          >
            {t("detail.notOpen")}
          </p>
        )}

        {!hasRules && (
          <p
            role="alert"
            className="
              mt-4 rounded-xl
              bg-[#FFD21A]/10 p-4
              text-sm text-[#785800]
            "
          >
            {t("rules.submissionBlocked")}
          </p>
        )}

        {!quiz.isValid && isContestOpen && (
          <p
            role="alert"
            className="
              mt-4 rounded-xl
              bg-[#FFD21A]/10 p-4
              text-sm text-[#785800]
            "
          >
            {t("quiz.invalidQuiz")}
          </p>
        )}

        {!enabled && (
          <p
            role="status"
            className="
              mt-4 rounded-xl
              bg-[#F3FAF6] p-4
              text-sm text-[#52665B]
            "
          >
            {t("states.unavailable")}
          </p>
        )}

        {/* START BUTTON */}

        <button
          type="button"
          disabled={!canStart}
          onClick={handleStart}
          className={`
            ${PRIMARY_BUTTON}
            mt-6 w-full
          `}
        >
          {t("quiz.startQuiz")}

          <ArrowRight
            size={19}
            aria-hidden="true"
          />
        </button>

      </section>
    );
  }

  // =======================================================
  // ACTIVE QUIZ
  // =======================================================

  return (
    <div className="min-w-0 space-y-5">

      {/* PROGRESS */}

      <QuizProgress
        questions={quiz.questions}
        answers={quiz.answers}
        currentQuestionIndex={
          quiz.currentQuestionIndex
        }
        onQuestionSelect={
          quiz.goToQuestion
        }
        disabled={quiz.isLocked}
      />

      {/* CONTEST AVAILABILITY */}

      {!isContestOpen && (
        <div
          role="alert"
          className="
            flex items-start gap-3
            rounded-xl border
            border-[#FFD21A]/40
            bg-[#FFD21A]/10 p-4
            text-[#785800]
          "
        >
          <Clock
            size={23}
            className="shrink-0"
            aria-hidden="true"
          />

          <p className="text-sm font-medium">
            {t("detail.notOpen")}
          </p>
        </div>
      )}

      {!hasRules && (
        <div
          role="alert"
          className="
            rounded-xl border
            border-[#FFD21A]/40
            bg-[#FFD21A]/10 p-4
            text-sm text-[#785800]
          "
        >
          {t("rules.submissionBlocked")}
        </div>
      )}

      {!quiz.isValid && isContestOpen && (
        <div
          role="alert"
          className="
            rounded-xl border
            border-[#FFD21A]/40
            bg-[#FFD21A]/10 p-4
            text-sm text-[#785800]
          "
        >
          {t("quiz.invalidQuiz")}
        </div>
      )}

      {!enabled && (
        <div
          role="status"
          className="
            rounded-xl border
            border-[#DCE9E0]
            bg-white p-4
            text-sm text-[#52665B]
          "
        >
          {t("states.unavailable")}
        </div>
      )}

      {/* SUBMISSION IN PROGRESS */}

      {quiz.isBusy && (
        <div
          role="status"
          aria-busy="true"
          className="
            flex items-center gap-3
            rounded-xl border
            border-[#B6DEC5]
            bg-[#E1F5E8] p-4
            text-[#007D36]
          "
        >
          <LoaderCircle
            size={23}
            className="shrink-0 animate-spin"
            aria-hidden="true"
          />

          <p className="text-sm font-semibold">
            {quiz.submissionStatus === "checking"
              ? t("quiz.checkingParticipation")
              : t("quiz.submitting")}
          </p>
        </div>
      )}

      {/* UNCERTAIN SUBMISSION */}

      {quiz.submissionUncertain && (
        <section
          className="
            rounded-2xl border
            border-[#FFD21A]/50
            bg-white p-5 shadow-sm
          "
        >
          <div
            role="alert"
            className="flex items-start gap-3"
          >
            <AlertCircle
              size={25}
              className="
                shrink-0 text-[#785800]
              "
              aria-hidden="true"
            />

            <div className="min-w-0">

              <h3
                className="
                  font-bold text-[#785800]
                "
              >
                {t("quiz.submissionUncertainTitle")}
              </h3>

              <p
                className="
                  mt-2 text-sm leading-relaxed
                  text-[#52665B]
                "
              >
                {t("quiz.submissionUncertain")}
              </p>

            </div>
          </div>

          <button
            type="button"
            disabled={quiz.isBusy}
            onClick={() => {
              void handleCheckSubmission();
            }}
            className={`
              ${SECONDARY_BUTTON}
              mt-4 w-full
            `}
          >
            <RefreshCw
              size={18}
              aria-hidden="true"
            />

            {t("actions.checkParticipation")}
          </button>

        </section>
      )}

      {/* SUBMISSION ERROR */}

      {quiz.submissionStatus === "failed" &&
        quiz.submissionError && (
          <div
            role="alert"
            className="
              flex items-start gap-3
              rounded-xl border
              border-red-200
              bg-red-50 p-4
              text-red-700
            "
          >
            <AlertCircle
              size={23}
              className="shrink-0"
              aria-hidden="true"
            />

            <p className="text-sm font-medium">
              {t(
                getSubmissionErrorKey(
                  quiz.submissionError,
                ),
              )}
            </p>
          </div>
        )}

      {/* AUTOMATIC DRAFT SAVE ERROR */}
      {quiz.draftSaveFailed && (
        <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">
          {t("quiz.draftSaveFailed")}
        </p>
      )}

      {/* MAIN CONTENT */}

      <div
        ref={contentRef}
        tabIndex={-1}
        aria-label={t("quiz.title")}
        className="
          min-w-0 scroll-mt-28
          space-y-5 outline-none
        "
      >
        {/* QUESTION STEP */}

        {quiz.step === "questions" &&
          quiz.currentQuestion && (
            <>
              <QuizQuestion
                key={quiz.currentQuestion.id}
                question={quiz.currentQuestion}
                currentQuestionIndex={
                  quiz.currentQuestionIndex
                }
                totalQuestions={
                  quiz.questions.length
                }
                selectedChoiceId={
                  quiz.selectedChoiceId
                }
                onSelectAnswer={
                  quiz.selectAnswer
                }
                disabled={quiz.isLocked}
              />

              {/* QUESTION NAVIGATION */}

              <div
                className="
                  flex flex-wrap
                  items-center
                  justify-between gap-3
                  rounded-2xl border
                  border-[#DCE9E0]
                  bg-white p-4 shadow-sm
                "
              >
                <button
                  type="button"
                  disabled={!quiz.canGoPrevious}
                  onClick={
                    quiz.previousQuestion
                  }
                  className={SECONDARY_BUTTON}
                >
                  <ArrowLeft
                    size={18}
                    aria-hidden="true"
                  />

                  {t("quiz.previous")}
                </button>

                {quiz.progress.isComplete ? (
                  <button
                    type="button"
                    disabled={quiz.isLocked}
                    onClick={quiz.openReview}
                    className={PRIMARY_BUTTON}
                  >
                    <ClipboardCheck
                      size={19}
                      aria-hidden="true"
                    />

                    {t("quiz.review")}
                  </button>
                ) : quiz.isLastQuestion ? (
                  <button
                    type="button"
                    disabled={quiz.isLocked}
                    onClick={
                      quiz.goToFirstUnanswered
                    }
                    className={PRIMARY_BUTTON}
                  >
                    {t("quiz.goToUnanswered")}

                    <ArrowRight
                      size={18}
                      aria-hidden="true"
                    />
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={!quiz.canGoNext}
                    onClick={quiz.nextQuestion}
                    className={PRIMARY_BUTTON}
                  >
                    {t("quiz.next")}

                    <ArrowRight
                      size={18}
                      aria-hidden="true"
                    />
                  </button>
                )}
              </div>

            </>
          )}

        {/* REVIEW STEP */}

        {quiz.step === "review" && (
          <>
            <QuizReview
              questions={quiz.questions}
              answers={quiz.answers}
              onEditQuestion={
                quiz.goToQuestion
              }
              disabled={quiz.isLocked}
            />

            <QuizRulesAcceptance
              rules={contest.rules}
              acceptedRules={
                quiz.acceptedRules
              }
              onAcceptedRulesChange={
                quiz.setAcceptedRules
              }
              disabled={quiz.isLocked}
            />

            {/* FINAL ACTIONS */}

            <section
              className="
                rounded-2xl border
                border-[#DCE9E0]
                bg-white p-4 shadow-sm
                sm:p-6
              "
            >
              <div
                className="
                  flex items-start gap-3
                "
              >
                <ShieldCheck
                  size={25}
                  className="
                    shrink-0 text-[#007D36]
                  "
                  aria-hidden="true"
                />

                <p
                  className="
                    text-sm leading-relaxed
                    text-[#52665B]
                  "
                >
                  {t(isGuest ? "quiz.guestAccessNotice" : "quiz.finalSubmissionNotice")}
                </p>
              </div>

              <div
                className="
                  mt-5 flex flex-col gap-3
                  sm:flex-row
                  sm:justify-between
                "
              >
                <button
                  type="button"
                  disabled={quiz.isLocked}
                  onClick={
                    quiz.backToQuestions
                  }
                  className={SECONDARY_BUTTON}
                >
                  <ArrowLeft
                    size={18}
                    aria-hidden="true"
                  />

                  {t("quiz.backToQuestions")}
                </button>

                {isGuest ? (
                  <div className="flex flex-wrap gap-3">
                    <button type="button" disabled={!canAuthenticate}
                      onClick={() => handleAuthentication("/login")}
                      className={PRIMARY_BUTTON}>
                      {t("actions.login")}
                    </button>
                    <button type="button" disabled={!canAuthenticate}
                      onClick={() => handleAuthentication("/register")}
                      className={SECONDARY_BUTTON}>
                      {t("actions.register")}
                    </button>
                  </div>
                ) : (
                <button
                  type="button"
                  disabled={
                    !canConfirmSubmission
                  }
                  onClick={
                    handleOpenConfirmation
                  }
                  className={PRIMARY_BUTTON}
                >
                  {quiz.isBusy ? (
                    <LoaderCircle
                      size={19}
                      className="animate-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <Send
                      size={19}
                      aria-hidden="true"
                    />
                  )}

                  {quiz.submissionStatus === "checking"
                    ? t("quiz.checkingParticipation")
                    : quiz.isBusy
                      ? t("quiz.submitting")
                      : t("quiz.submit")}
                </button>
                )}
              </div>
              {isGuest && draftSaveFailed && !quiz.draftSaveFailed && (
                <p role="alert" className="mt-4 text-sm text-red-700">
                  {t("quiz.draftSaveFailed")}
                </p>
              )}
            </section>
          </>
        )}

      </div>

      {/* CONFIRMATION DIALOG */}

      <dialog
        ref={confirmationDialogRef}
        aria-labelledby="quiz-confirm-title"
        aria-describedby="quiz-confirm-description"
        onClose={() =>
          setConfirmationOpen(false)
        }
        onCancel={() =>
          setConfirmationOpen(false)
        }
        className="
          fixed inset-0 m-auto
          w-[calc(100%-2rem)]
          max-w-lg
          max-h-[calc(100dvh-2rem)]
          overflow-y-auto
          rounded-2xl border
          border-[#DCE9E0]
          bg-white p-6 shadow-2xl
          backdrop:bg-[#003D24]/60
          sm:p-8
        "
      >
        <div
          className="
            mx-auto flex h-16 w-16
            items-center justify-center
            rounded-full bg-[#E1F5E8]
            text-[#007D36]
          "
        >
          <ShieldCheck
            size={34}
            aria-hidden="true"
          />
        </div>

        <h2
          id="quiz-confirm-title"
          className="
            mt-5 text-center
            text-xl font-extrabold
            text-[#003D24]
            sm:text-2xl
          "
        >
          {t("quiz.confirmTitle")}
        </h2>

        <p
          id="quiz-confirm-description"
          className="
            mt-3 text-center
            text-sm leading-relaxed
            text-[#52665B]
            sm:text-base
          "
        >
          {t("quiz.confirmDescription")}
        </p>

        <div
          className="
            mt-5 rounded-xl
            bg-[#F3FAF6] p-4
          "
        >
          <div
            className="
              flex items-center gap-2
              text-sm font-medium
              text-[#007D36]
            "
          >
            <CheckCircle
              size={18}
              aria-hidden="true"
            />

            {t("quiz.progress", {
              answered:
                quiz.progress.answeredQuestions,
              total:
                quiz.progress.totalQuestions,
            })}
          </div>

          <div
            className="
              mt-3 flex items-center gap-2
              text-sm font-medium
              text-[#007D36]
            "
          >
            <CheckCircle
              size={18}
              aria-hidden="true"
            />

            {t("rules.accepted")}
          </div>
        </div>

        <div
          className="
            mt-6 grid gap-3
            sm:grid-cols-2
          "
        >
          <button
            type="button"
            autoFocus
            onClick={() =>
              setConfirmationOpen(false)
            }
            className={SECONDARY_BUTTON}
          >
            {t("actions.cancel")}
          </button>

          <button
            type="button"
            disabled={!canConfirmSubmission}
            onClick={() => {
              void handleConfirmSubmission();
            }}
            className={PRIMARY_BUTTON}
          >
            <Send
              size={18}
              aria-hidden="true"
            />

            {t("quiz.confirmSubmit")}
          </button>
        </div>

      </dialog>

    </div>
  );
}