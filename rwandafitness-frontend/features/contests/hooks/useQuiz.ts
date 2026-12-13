// features/contests/hooks/useQuiz.ts

"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  ApiError,
  getAuthToken,
} from "@/lib/api-client";

import {
  DEFAULT_CONTEST_LANGUAGE,
} from "../constants/contest.constants";

import type {
  ContestLanguage,
  Question,
} from "../types/contest.types";

import type {
  MyParticipation,
  ParticipationResult,
} from "../types/participation.types";

import {
  participationService,
} from "../services/participation.service";

import {
  buildQuizSubmitPayload,
  canSubmitQuiz,
  getQuizProgress,
  getSelectedQuizChoice,
  getUnansweredQuizQuestions,
  isQuizQuestionAnswered,
  isValidQuiz,
  removeQuizAnswer,
  sanitizeQuizAnswers,
  setQuizAnswer,
  sortQuizQuestions,
  type QuizAnswers,
  type QuizProgressValue,
} from "../utils/quiz.utils";

import {
  loadQuizDraft,
  saveQuizDraft,
  clearQuizDraft,
  type QuizDraftOwner,
} from "../utils/quiz-draft.utils";

// =========================================================
// TYPES
// =========================================================

export type QuizStep =
  | "questions"
  | "review"
  | "submitted";

export type QuizSubmissionStatus =
  | "idle"
  | "submitting"
  | "checking"
  | "uncertain"
  | "failed"
  | "success";

export type QuizSubmissionOutcome =
  | {
      type: "submitted";
      result: ParticipationResult;
    }
  | {
      type: "recovered";
      participation: MyParticipation;
    };

export interface UseQuizOptions {
  slug: string;
  questions: readonly Question[];

  language?: ContestLanguage;

  rules?: string;

  enabled?: boolean;

  submissionEnabled?: boolean;

  // The parent must remount this hook when owner or session changes.
  owner: QuizDraftOwner;
  sessionToken: string | null;
}

export interface UseQuizResult {
  // Quiz structure
  questions: Question[];
  isValid: boolean;

  // Navigation
  step: QuizStep;
  currentQuestionIndex: number;
  currentQuestion: Question | null;
  isFirstQuestion: boolean;
  isLastQuestion: boolean;
  canGoPrevious: boolean;
  canGoNext: boolean;
  canReview: boolean;

  // Answers
  answers: QuizAnswers;
  selectedChoiceId: number | null;
  currentQuestionAnswered: boolean;
  unansweredQuestions: Question[];

  // Progress
  progress: QuizProgressValue;

  // Rules
  acceptedRules: boolean;

  // Draft
  draftReady: boolean;
  draftRestored: boolean;
  draftSaveFailed: boolean;

  saveDraft: () => boolean;
  clearDraft: () => void;

  // Submission
  canSubmit: boolean;
  isBusy: boolean;
  isLocked: boolean;
  submissionStatus: QuizSubmissionStatus;
  submissionOutcome: QuizSubmissionOutcome | null;
  submissionError: ApiError | null;
  submissionUncertain: boolean;

  // Actions
  selectAnswer: (
    questionId: number,
    choiceId: number,
  ) => void;

  clearAnswer: (
    questionId: number,
  ) => void;

  goToQuestion: (
    index: number,
  ) => void;

  previousQuestion: () => void;
  nextQuestion: () => void;
  goToFirstUnanswered: () => void;

  openReview: () => void;
  backToQuestions: () => void;

  setAcceptedRules: (
    accepted: boolean,
  ) => void;

  submit: () => Promise<
    QuizSubmissionOutcome | null
  >;

  checkSubmission: () => Promise<
    QuizSubmissionOutcome | null
  >;

  reset: () => void;
}

// =========================================================
// ERROR NORMALIZATION
// =========================================================

function normalizeQuizError(
  error: unknown,
): ApiError {
  if (error instanceof ApiError) {
    return error;
  }

  return new ApiError(
    "Unexpected quiz submission error.",
    0,
    "unexpected_error",
  );
}

// =========================================================
// SUBMISSION RECONCILIATION
// =========================================================

function requiresSubmissionCheck(
  error: ApiError,
): boolean {
  return (
    error.isNetworkError ||
    error.isServerError ||
    error.status === 408 ||
    error.code === "already_participated" ||
    error.code === "invalid_response"
  );
}

// =========================================================
// RESPONSE VALIDATION
// =========================================================

function isValidSubmissionResult(
  result: ParticipationResult | null | undefined,
  slug: string,
): result is ParticipationResult {
  return (
    result !== null &&
    result !== undefined &&
    Number.isSafeInteger(result.id) &&
    result.id > 0 &&
    result.contest_slug === slug &&
    result.accepted_rules === true
  );
}

function isValidRecoveredParticipation(
  participation: MyParticipation | null | undefined,
  slug: string,
): participation is MyParticipation {
  return (
    participation !== null &&
    participation !== undefined &&
    Number.isSafeInteger(participation.id) &&
    participation.id > 0 &&
    participation.contest_slug === slug &&
    participation.accepted_rules === true
  );
}

// =========================================================
// HOOK
// =========================================================

export function useQuiz({
  slug,
  questions,
  language = DEFAULT_CONTEST_LANGUAGE,
  rules = "",
  enabled = true,
  submissionEnabled = false,
  owner,
  sessionToken,
}: UseQuizOptions): UseQuizResult {

  const normalizedSlug = slug.trim();
  const ownerType = owner.type;
  const ownerId = owner.type === "guest" ? owner.draftId : owner.userId;
  const stableOwner = useMemo<QuizDraftOwner>(() =>
    ownerType === "guest"
      ? {type: "guest", draftId: String(ownerId)}
      : {type: "user", userId: Number(ownerId)},
    [ownerType, ownerId],
  );
  const sessionMatches = useCallback(() =>
    getAuthToken() === sessionToken &&
    (ownerType === "guest" ? sessionToken === null : Boolean(sessionToken)),
    [sessionToken, ownerType],
  );
  const [draftSaveFailed, setDraftSaveFailed] = useState(false);

  // =======================================================
  // QUIZ STATE
  // =======================================================

  const [step, setStep] =
    useState<QuizStep>("questions");

  const [
    currentQuestionIndex,
    setCurrentQuestionIndex,
  ] = useState(0);

  const [rawAnswers, setRawAnswers] =
    useState<QuizAnswers>({});

  const [
    acceptedRules,
    setAcceptedRulesState,
  ] = useState(false);

  // =======================================================
  // DRAFT STATE
  // =======================================================

  const [
    draftReady,
    setDraftReady,
  ] = useState(false);

  const [
    draftRestored,
    setDraftRestored,
  ] = useState(false);

  const draftEditedRef = useRef(false);

  const draftInitializedRef =
    useRef(false);

  // =======================================================
  // SUBMISSION STATE
  // =======================================================

  const [
    submissionStatus,
    setSubmissionStatus,
  ] = useState<QuizSubmissionStatus>("idle");

  const [
    submissionOutcome,
    setSubmissionOutcome,
  ] = useState<QuizSubmissionOutcome | null>(
    null,
  );

  const [
    submissionError,
    setSubmissionError,
  ] = useState<ApiError | null>(null);

  // =======================================================
  // SYNCHRONOUS SUBMISSION GUARDS
  // =======================================================

  const operationRef = useRef(false);

  const completedRef = useRef(false);

  const uncertainRef = useRef(false);

  const mountedRef = useRef(false);

  const submissionTokenRef =
    useRef<string | null>(null);

  const originalSubmissionErrorRef =
    useRef<ApiError | null>(null);

  // =======================================================
  // COMPONENT LIFECYCLE
  // =======================================================

  useEffect(() => {
    mountedRef.current = true;

    return () => {
      mountedRef.current = false;
    };
  }, []);

  // =======================================================
  // SORTED QUESTIONS
  // =======================================================

  const sortedQuestions = useMemo(
    () => sortQuizQuestions(questions),
    [questions],
  );

  const isValid = useMemo(
    () => isValidQuiz(sortedQuestions),
    [sortedQuestions],
  );

  // =======================================================
  // RESTORE TEMPORARY DRAFT
  //
  // Restore only once per mounted quiz.
  // Rules acceptance must always be renewed.
  // =======================================================

  useEffect(() => {
    if (draftInitializedRef.current) {
      return;
    }

    if (
      !sessionMatches() ||
      !enabled ||
      !normalizedSlug ||
      !isValid ||
      !rules.trim()
    ) {
      return;
    }

    draftInitializedRef.current = true;

    const draft = loadQuizDraft({
      slug: normalizedSlug,
      language,
      questions: sortedQuestions,
      rules,
      owner: stableOwner,
    });

    if (draft) {
      setRawAnswers(draft.answers);

      setCurrentQuestionIndex(
        draft.currentQuestionIndex,
      );

      setStep(draft.step);

      setAcceptedRulesState(false);

      setDraftRestored(true);
    }

    setDraftReady(true);

  }, [
    normalizedSlug,
    language,
    sortedQuestions,
    rules,
    isValid,
    enabled,
    stableOwner,
    sessionMatches,
  ]);

  // =======================================================
  // SANITIZED ANSWERS
  // =======================================================

  const answers = useMemo(
    () =>
      sanitizeQuizAnswers(
        sortedQuestions,
        rawAnswers,
      ),
    [sortedQuestions, rawAnswers],
  );

  // =======================================================
  // CURRENT QUESTION
  // =======================================================

  const safeQuestionIndex = Math.min(
    Math.max(currentQuestionIndex, 0),
    Math.max(sortedQuestions.length - 1, 0),
  );

  const currentQuestion =
    sortedQuestions[safeQuestionIndex] ?? null;

  const isFirstQuestion =
    safeQuestionIndex === 0;

  const isLastQuestion =
    sortedQuestions.length > 0 &&
    safeQuestionIndex ===
      sortedQuestions.length - 1;

  // =======================================================
  // CURRENT ANSWER
  // =======================================================

  const selectedChoiceId = currentQuestion
    ? getSelectedQuizChoice(
        currentQuestion,
        answers,
      )?.id ?? null
    : null;

  const currentQuestionAnswered =
    currentQuestion !== null &&
    isQuizQuestionAnswered(
      currentQuestion,
      answers,
    );

  // =======================================================
  // PROGRESS
  // =======================================================

  const progress = useMemo(
    () =>
      getQuizProgress(
        sortedQuestions,
        answers,
      ),
    [sortedQuestions, answers],
  );

  const unansweredQuestions = useMemo(
    () =>
      getUnansweredQuizQuestions(
        sortedQuestions,
        answers,
      ),
    [sortedQuestions, answers],
  );

  // =======================================================
  // SUBMISSION FLAGS
  // =======================================================

  const isBusy =
    submissionStatus === "submitting" ||
    submissionStatus === "checking";

  const submissionUncertain =
    submissionStatus === "uncertain";

  const isLocked =
    !draftReady ||
    !sessionMatches() ||
    !enabled ||
    !isValid ||
    isBusy ||
    submissionUncertain ||
    submissionStatus === "success";

  const canGoPrevious =
    !isLocked &&
    step === "questions" &&
    !isFirstQuestion;

  const canGoNext =
    !isLocked &&
    step === "questions" &&
    currentQuestionAnswered &&
    !isLastQuestion;

  // Public access to review.

  const canReview =
    !isLocked &&
    progress.isComplete;

  // Authenticated and verified submission only.

  const canSubmit =
    draftReady &&
    ownerType === "user" &&
    submissionEnabled &&
    !isLocked &&
    normalizedSlug.length > 0 &&
    rules.trim().length > 0 &&
    step === "review" &&
    canSubmitQuiz(
      sortedQuestions,
      answers,
      acceptedRules,
    );

  // =======================================================
  // EDITING GUARD
  // =======================================================

  const canEdit = useCallback(() => {
    return (
      mountedRef.current &&
      sessionMatches() &&
      draftReady &&
      enabled &&
      isValid &&
      !operationRef.current &&
      !completedRef.current &&
      !uncertainRef.current
    );
  }, [
    draftReady,
    enabled,
    isValid,
    sessionMatches,
  ]);

  // =======================================================
  // CLEAR RECOVERABLE ERROR
  // =======================================================

  const clearRecoverableError =
    useCallback(() => {
      setSubmissionError(null);

      setSubmissionStatus((status) =>
        status === "failed"
          ? "idle"
          : status,
      );
    }, []);

  // =======================================================
  // SELECT ANSWER
  // =======================================================

  const selectAnswer = useCallback(
    (
      questionId: number,
      choiceId: number,
    ) => {
      if (!canEdit()) {
        return;
      }

      draftEditedRef.current = true;
      setRawAnswers((previous) =>
        setQuizAnswer(
          sortedQuestions,
          previous,
          questionId,
          choiceId,
        ),
      );

      clearRecoverableError();
    },
    [
      canEdit,
      sortedQuestions,
      clearRecoverableError,
    ],
  );

  // =======================================================
  // CLEAR ANSWER
  // =======================================================

  const clearAnswer = useCallback(
    (questionId: number) => {
      if (!canEdit()) {
        return;
      }

      draftEditedRef.current = true;
      setRawAnswers((previous) =>
        removeQuizAnswer(
          previous,
          questionId,
        ),
      );

      clearRecoverableError();
    },
    [
      canEdit,
      clearRecoverableError,
    ],
  );

  // =======================================================
  // QUESTION NAVIGATION
  // =======================================================

  const goToQuestion = useCallback(
    (index: number) => {
      if (
        !canEdit() ||
        !Number.isSafeInteger(index) ||
        index < 0 ||
        index >= sortedQuestions.length
      ) {
        return;
      }

      setCurrentQuestionIndex(index);
      setStep("questions");
    },
    [
      canEdit,
      sortedQuestions.length,
    ],
  );

  const previousQuestion = useCallback(() => {
    if (
      !canEdit() ||
      step !== "questions" ||
      safeQuestionIndex <= 0
    ) {
      return;
    }

    goToQuestion(safeQuestionIndex - 1);
  }, [
    canEdit,
    step,
    safeQuestionIndex,
    goToQuestion,
  ]);

  const nextQuestion = useCallback(() => {
    if (
      !canEdit() ||
      step !== "questions" ||
      !currentQuestionAnswered ||
      safeQuestionIndex >=
        sortedQuestions.length - 1
    ) {
      return;
    }

    goToQuestion(safeQuestionIndex + 1);
  }, [
    canEdit,
    step,
    currentQuestionAnswered,
    safeQuestionIndex,
    sortedQuestions.length,
    goToQuestion,
  ]);

  // =======================================================
  // FIRST UNANSWERED QUESTION
  // =======================================================

  const goToFirstUnanswered =
    useCallback(() => {
      if (!canEdit()) {
        return;
      }

      const index =
        sortedQuestions.findIndex(
          (question) =>
            !isQuizQuestionAnswered(
              question,
              answers,
            ),
        );

      if (index >= 0) {
        goToQuestion(index);
      }
    }, [
      canEdit,
      sortedQuestions,
      answers,
      goToQuestion,
    ]);

  // =======================================================
  // REVIEW
  // =======================================================

  const openReview = useCallback(() => {
    if (!canEdit()) {
      return;
    }

    if (!progress.isComplete) {
      goToFirstUnanswered();
      return;
    }

    setStep("review");
  }, [
    canEdit,
    progress.isComplete,
    goToFirstUnanswered,
  ]);

  const backToQuestions =
    useCallback(() => {
      if (!canEdit()) {
        return;
      }

      setStep("questions");
    }, [canEdit]);

  // =======================================================
  // ACCEPT RULES
  // =======================================================

  const setAcceptedRules = useCallback(
    (accepted: boolean) => {
      if (!canEdit()) {
        return;
      }

      setAcceptedRulesState(accepted);

      clearRecoverableError();
    },
    [
      canEdit,
      clearRecoverableError,
    ],
  );

  // =======================================================
  // SAVE TEMPORARY GUEST DRAFT
  //
  // Called explicitly before authentication.
  // Never store credentials or authentication tokens.
  // =======================================================

  const saveDraft = useCallback((): boolean => {
    if (
      !canEdit() ||
      !normalizedSlug ||
      !rules.trim() ||
      !sessionMatches() ||
      step === "submitted"
    ) {
      return false;
    }

    const saved = saveQuizDraft({
      slug: normalizedSlug,
      language,
      questions: sortedQuestions,
      rules,
      answers,
      owner: stableOwner,
      currentQuestionIndex:
        safeQuestionIndex,
      step,
    });
    setDraftSaveFailed(!saved);
    return saved;

  }, [
    canEdit,
    normalizedSlug,
    language,
    sortedQuestions,
    rules,
    answers,
    safeQuestionIndex,
    step,
    stableOwner,
    sessionMatches,
  ]);

  // =======================================================
  // CLEAR TEMPORARY DRAFT
  // =======================================================

  const clearDraft = useCallback(() => {
    if (!sessionMatches()) return;
    const cleared = clearQuizDraft(normalizedSlug, language, stableOwner);
    setDraftSaveFailed(!cleared);
  }, [normalizedSlug, language, stableOwner, sessionMatches]);

  // Autosave only after restoration, and only when editable.
  // Empty answers remove the draft instead of recreating it after reset.
  useEffect(() => {
    if (!canEdit() || step === "submitted") return;
    if (Object.keys(answers).length === 0) {
      if (draftEditedRef.current) clearDraft();
      return;
    }
    saveDraft();
  }, [canEdit, step, answers, clearDraft, saveDraft]);

  // =======================================================
  // COMPLETE SUBMISSION
  // =======================================================

  const completeSubmission = useCallback(
    (
      outcome: QuizSubmissionOutcome,
    ): QuizSubmissionOutcome => {
      completedRef.current = true;
      uncertainRef.current = false;

      submissionTokenRef.current = null;
      originalSubmissionErrorRef.current = null;

      clearDraft();

      if (mountedRef.current) {
        setSubmissionOutcome(outcome);
        setSubmissionError(null);
        setSubmissionStatus("success");
        setStep("submitted");
        setDraftRestored(false);
      }

      return outcome;
    },
    [clearDraft],
  );

  // =======================================================
  // MARK SUBMISSION AS UNCERTAIN
  // =======================================================

  const markSubmissionUncertain =
    useCallback((error: ApiError) => {
      uncertainRef.current = true;

      if (mountedRef.current) {
        setSubmissionError(error);
        setSubmissionStatus("uncertain");
      }
    }, []);

  // =======================================================
  // RECONCILE WITH DJANGO
  // =======================================================

  const reconcileSubmission = useCallback(
    async (
      originalError: ApiError | null,
    ): Promise<QuizSubmissionOutcome | null> => {

      if (!mountedRef.current) {
        return null;
      }

      // Preserve the initial submission error.
      // A failed verification must not overwrite it.

      if (
        originalError &&
        !originalSubmissionErrorRef.current
      ) {
        originalSubmissionErrorRef.current =
          originalError;
      }

      const expectedToken =
        submissionTokenRef.current;

      if (
        !expectedToken ||
        getAuthToken() !== expectedToken
      ) {
        markSubmissionUncertain(
          new ApiError(
            "Authentication changed.",
            401,
            "authentication_required",
          ),
        );

        return null;
      }

      setSubmissionStatus("checking");

      try {
        const status =
          await participationService.getMyParticipation(
            normalizedSlug,
            {
              language,
            },
          );

        if (!mountedRef.current) {
          return null;
        }

        // Ensure the same authenticated session.

        if (
          getAuthToken() !== expectedToken
        ) {
          markSubmissionUncertain(
            new ApiError(
              "Authentication changed.",
              401,
              "authentication_required",
            ),
          );

          return null;
        }

        // -----------------------------------------------
        // Participation already exists.
        // -----------------------------------------------

        if (
          status?.has_participated === true &&
          isValidRecoveredParticipation(
            status.participation,
            normalizedSlug,
          )
        ) {
          return completeSubmission({
            type: "recovered",
            participation:
              status.participation,
          });
        }

        // -----------------------------------------------
        // No participation currently visible.
        //
        // This does not prove that an interrupted POST
        // has finished processing on the server.
        // -----------------------------------------------

        if (
          status?.has_participated === false &&
          status.participation === null
        ) {
          const initialError =
            originalSubmissionErrorRef.current;

          markSubmissionUncertain(
            initialError ??
              new ApiError(
                "Participation has not yet been confirmed.",
                0,
                "submission_uncertain",
              ),
          );

          return null;
        }

        // -----------------------------------------------
        // Unexpected API response.
        // -----------------------------------------------

        markSubmissionUncertain(
          new ApiError(
            "Invalid participation status.",
            0,
            "invalid_response",
          ),
        );

        return null;

      } catch (error: unknown) {
        if (!mountedRef.current) {
          return null;
        }

        markSubmissionUncertain(
          normalizeQuizError(error),
        );

        return null;
      }
    },
    [
      normalizedSlug,
      language,
      completeSubmission,
      markSubmissionUncertain,
    ],
  );

  // =======================================================
  // MANUAL SUBMISSION CHECK
  // =======================================================

  const checkSubmission = useCallback(
    async (): Promise<
      QuizSubmissionOutcome | null
    > => {
      if (
        !mountedRef.current ||
        operationRef.current ||
        completedRef.current ||
        !uncertainRef.current ||
        !normalizedSlug
      ) {
        return null;
      }

      operationRef.current = true;

      try {
        return await reconcileSubmission(
          originalSubmissionErrorRef.current,
        );

      } finally {
        operationRef.current = false;
      }
    },
    [
      normalizedSlug,
      reconcileSubmission,
    ],
  );

  // =======================================================
  // SUBMIT QUIZ
  //
  // Public quiz access does not grant permission
  // to submit an official participation.
  // =======================================================

  const submit = useCallback(
    async (): Promise<
      QuizSubmissionOutcome | null
    > => {
      if (
        !mountedRef.current ||
        operationRef.current ||
        completedRef.current ||
        uncertainRef.current ||
        !draftReady ||
        !sessionMatches() ||
        ownerType !== "user" ||
        !enabled ||
        !submissionEnabled ||
        !normalizedSlug ||
        !rules.trim() ||
        step !== "review"
      ) {
        return null;
      }

      // -----------------------------------------------
      // Validate submission payload.
      // -----------------------------------------------

      const payload = buildQuizSubmitPayload(
        sortedQuestions,
        answers,
        acceptedRules,
      );

      if (!payload) {
        setSubmissionError(
          new ApiError(
            "Incomplete quiz submission.",
            400,
            "invalid_submission",
          ),
        );

        setSubmissionStatus("failed");

        return null;
      }

      // -----------------------------------------------
      // Authentication is mandatory.
      // -----------------------------------------------

      const token = getAuthToken();

      if (!token) {
        setSubmissionError(
          new ApiError(
            "Authentication required.",
            401,
            "authentication_required",
          ),
        );

        setSubmissionStatus("failed");

        return null;
      }

      // -----------------------------------------------
      // Lock synchronously before sending the POST.
      // -----------------------------------------------

      operationRef.current = true;

      submissionTokenRef.current = token;

      originalSubmissionErrorRef.current = null;

      setSubmissionError(null);
      setSubmissionStatus("submitting");

      try {
        const result =
          await participationService.submit(
            normalizedSlug,
            payload,
            {
              language,
            },
          );

        if (!mountedRef.current) {
          return null;
        }

        // Do not expose a previous session's result.

        if (getAuthToken() !== token) {
          markSubmissionUncertain(
            new ApiError(
              "Authentication changed.",
              401,
              "authentication_required",
            ),
          );

          return null;
        }

        // ---------------------------------------------
        // Validate essential response fields.
        // ---------------------------------------------

        if (
          !isValidSubmissionResult(
            result,
            normalizedSlug,
          )
        ) {
          return await reconcileSubmission(
            new ApiError(
              "Invalid submission response.",
              0,
              "invalid_response",
            ),
          );
        }

        return completeSubmission({
          type: "submitted",
          result,
        });

      } catch (error: unknown) {
        if (!mountedRef.current) {
          return null;
        }

        if (getAuthToken() !== token) {
          markSubmissionUncertain(
            new ApiError(
              "Authentication changed.",
              401,
              "authentication_required",
            ),
          );

          return null;
        }

        const apiError =
          normalizeQuizError(error);

        if (
          requiresSubmissionCheck(apiError)
        ) {
          originalSubmissionErrorRef.current =
            apiError;

          return await reconcileSubmission(
            apiError,
          );
        }

        // ---------------------------------------------
        // Explicit submission failure.
        // ---------------------------------------------

        submissionTokenRef.current = null;

        originalSubmissionErrorRef.current = null;

        setSubmissionError(apiError);
        setSubmissionStatus("failed");

        return null;

      } finally {
        operationRef.current = false;
      }
    },
    [
      draftReady,
      sessionMatches,
      ownerType,
      enabled,
      submissionEnabled,
      normalizedSlug,
      rules,
      step,
      sortedQuestions,
      answers,
      acceptedRules,
      language,
      completeSubmission,
      reconcileSubmission,
      markSubmissionUncertain,
    ],
  );

  // =======================================================
  // RESET
  // =======================================================

  const reset = useCallback(() => {
    if (
      !mountedRef.current ||
      !sessionMatches() ||
      operationRef.current ||
      completedRef.current ||
      uncertainRef.current
    ) {
      return;
    }

    submissionTokenRef.current = null;

    originalSubmissionErrorRef.current = null;

    draftEditedRef.current = false;
    clearDraft();

    setRawAnswers({});
    setAcceptedRulesState(false);

    setCurrentQuestionIndex(0);
    setStep("questions");

    setDraftRestored(false);

    setSubmissionStatus("idle");
    setSubmissionError(null);
    setSubmissionOutcome(null);

  }, [clearDraft, sessionMatches]);

  // =======================================================
  // PUBLIC RESULT
  // =======================================================

  return {
    // Quiz structure
    questions: sortedQuestions,
    isValid,

    // Navigation
    step,
    currentQuestionIndex: safeQuestionIndex,
    currentQuestion,
    isFirstQuestion,
    isLastQuestion,
    canGoPrevious,
    canGoNext,
    canReview,

    // Answers
    answers,
    selectedChoiceId,
    currentQuestionAnswered,
    unansweredQuestions,

    // Progress
    progress,

    // Rules
    acceptedRules,

    // Draft
    draftReady,
    draftRestored,
    draftSaveFailed,

    saveDraft,
    clearDraft,

    // Submission
    canSubmit,
    isBusy,
    isLocked,
    submissionStatus,
    submissionOutcome,
    submissionError,
    submissionUncertain,

    // Actions
    selectAnswer,
    clearAnswer,

    goToQuestion,
    previousQuestion,
    nextQuestion,
    goToFirstUnanswered,

    openReview,
    backToQuestions,

    setAcceptedRules,

    submit,
    checkSubmission,
    reset,
  };
}