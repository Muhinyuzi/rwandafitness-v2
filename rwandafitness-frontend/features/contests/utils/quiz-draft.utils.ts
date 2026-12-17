
import type {
  ContestLanguage,
  Question,
} from "../types/contest.types";

import {
  getQuizProgress,
  isValidQuiz,
  sanitizeQuizAnswers,
  sortQuizQuestions,
  sortQuizChoices,
  type QuizAnswers,
} from "./quiz.utils";

// =========================================================
// CONSTANTS
// =========================================================

const STORAGE_PREFIX = "rf_contest_draft:v2";

const DRAFT_VERSION = 2;

const DRAFT_TTL_MS = 24 * 60 * 60 * 1000;

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// =========================================================
// TYPES
// =========================================================

export type QuizDraftStep =
  | "questions"
  | "review";

export type QuizDraftOwner =
  | {
      type: "guest";
      draftId: string;
    }
  | {
      type: "user";
      userId: number;
    };

export interface QuizDraftContext {
  slug: string;
  language: ContestLanguage;
  questions: readonly Question[];
  rules: string;
  owner: QuizDraftOwner;
}

export interface QuizDraft {
  version: number;
  slug: string;
  language: ContestLanguage;
  owner: QuizDraftOwner;
  signature: string;
  answers: QuizAnswers;
  currentQuestionIndex: number;
  step: QuizDraftStep;
  savedAt: number;
}

export interface SaveQuizDraftOptions
  extends QuizDraftContext {
  answers: QuizAnswers;
  currentQuestionIndex: number;
  step: QuizDraftStep;
}

export interface TransferQuizDraftOptions
  extends Omit<QuizDraftContext, "owner"> {
  guestDraftId: string;
  userId: number;
  overwriteExisting?: boolean;
}

export type QuizDraftTransferResult =
  | {
      status: "transferred";
      draft: QuizDraft;
      sourceCleared: boolean;
    }
  | {
      status: "not_found";
    }
  | {
      status: "conflict";
      existingDraft: QuizDraft;
    }
  | {
      status: "failed";
    };

// =========================================================
// BASIC VALIDATION
// =========================================================

function isRecord(
  value: unknown,
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

export function isValidGuestDraftId(
  value: unknown,
): value is string {
  return (
    typeof value === "string" &&
    UUID_PATTERN.test(value)
  );
}

function isValidUserId(
  value: unknown,
): value is number {
  return (
    typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value > 0
  );
}

function isValidLanguage(
  language: unknown,
): language is ContestLanguage {
  return language === "en" || language === "rw";
}

function isValidOwner(
  owner: unknown,
): owner is QuizDraftOwner {
  if (!isRecord(owner)) {
    return false;
  }

  if (owner.type === "guest") {
    return isValidGuestDraftId(owner.draftId);
  }

  if (owner.type === "user") {
    return isValidUserId(owner.userId);
  }

  return false;
}

// =========================================================
// OWNER HELPERS
// =========================================================

export function createGuestDraftOwner():
  QuizDraftOwner | null {
  if (typeof window === "undefined") {
    return null;
  }

  try {
    return {
      type: "guest",
      draftId: window.crypto.randomUUID(),
    };
  } catch {
    return null;
  }
}

export function createUserDraftOwner(
  userId: number,
): QuizDraftOwner | null {
  if (!isValidUserId(userId)) {
    return null;
  }

  return {
    type: "user",
    userId,
  };
}

function getOwnerKey(
  owner: QuizDraftOwner,
): string {
  if (owner.type === "guest") {
    return `guest:${owner.draftId.toLowerCase()}`;
  }

  return `user:${owner.userId}`;
}

function ownersMatch(
  first: QuizDraftOwner,
  second: QuizDraftOwner,
): boolean {
  return (
    getOwnerKey(first) ===
    getOwnerKey(second)
  );
}

// =========================================================
// STORAGE KEY
// =========================================================

function getDraftKey(
  slug: string,
  language: ContestLanguage,
  owner: QuizDraftOwner,
): string {
  return [
    STORAGE_PREFIX,
    getOwnerKey(owner),
    language,
    encodeURIComponent(slug.trim()),
  ].join(":");
}

// =========================================================
// QUIZ SIGNATURE
// =========================================================

function getQuizSignature(
  questions: readonly Question[],
  rules: string,
): string {
  return JSON.stringify({
    rules,

    questions: sortQuizQuestions(
      questions,
    ).map((question) => ({
      id: question.id,
      text: question.text,
      image: question.image,
      points: question.points,
      display_order: question.display_order,

      choices: sortQuizChoices(
        question.choices,
      ).map((choice) => ({
        id: choice.id,
        text: choice.text,
        display_order: choice.display_order,
      })),
    })),
  });
}

// =========================================================
// QUESTION INDEX
// =========================================================

function normalizeQuestionIndex(
  index: number,
  totalQuestions: number,
): number {
  if (!Number.isSafeInteger(index)) {
    return 0;
  }

  return Math.min(
    Math.max(index, 0),
    Math.max(totalQuestions - 1, 0),
  );
}

// =========================================================
// CONTEXT VALIDATION
// =========================================================

function isValidDraftContext(
  context: QuizDraftContext,
): boolean {
  return (
    typeof window !== "undefined" &&
    context.slug.trim().length > 0 &&
    context.rules.trim().length > 0 &&
    isValidLanguage(context.language) &&
    isValidOwner(context.owner) &&
    isValidQuiz(context.questions)
  );
}

// =========================================================
// EXPIRATION
// =========================================================

function isValidSavedAt(
  savedAt: unknown,
): savedAt is number {
  if (
    typeof savedAt !== "number" ||
    !Number.isFinite(savedAt)
  ) {
    return false;
  }

  const now = Date.now();

  return (
    savedAt > 0 &&
    savedAt <= now &&
    now - savedAt < DRAFT_TTL_MS
  );
}

// =========================================================
// CLEAR DRAFT
// =========================================================

export function clearQuizDraft(
  slug: string,
  language: ContestLanguage,
  owner: QuizDraftOwner,
): boolean {
  if (
    typeof window === "undefined" ||
    !slug.trim() ||
    !isValidLanguage(language) ||
    !isValidOwner(owner)
  ) {
    return false;
  }

  try {
    window.localStorage.removeItem(
      getDraftKey(
        slug,
        language,
        owner,
      ),
    );

    return true;
  } catch {
    return false;
  }
}

// =========================================================
// SAVE DRAFT
// =========================================================

export function saveQuizDraft({
  slug,
  language,
  owner,
  questions,
  rules,
  answers,
  currentQuestionIndex,
  step,
}: SaveQuizDraftOptions): boolean {
  if (
    !isValidDraftContext({
      slug,
      language,
      owner,
      questions,
      rules,
    })
  ) {
    return false;
  }

  try {
    const sanitizedAnswers =
      sanitizeQuizAnswers(
        questions,
        answers,
      );

    const progress =
      getQuizProgress(
        questions,
        sanitizedAnswers,
      );

    const draft: QuizDraft = {
      version: DRAFT_VERSION,

      slug: slug.trim(),

      language,

      owner,

      signature: getQuizSignature(
        questions,
        rules,
      ),

      answers: sanitizedAnswers,

      currentQuestionIndex:
        normalizeQuestionIndex(
          currentQuestionIndex,
          questions.length,
        ),

      step:
        step === "review" &&
        progress.isComplete
          ? "review"
          : "questions",

      savedAt: Date.now(),
    };

    window.localStorage.setItem(
      getDraftKey(
        slug,
        language,
        owner,
      ),
      JSON.stringify(draft),
    );

    return true;
  } catch {
    return false;
  }
}

// =========================================================
// LOAD DRAFT
// =========================================================

export function loadQuizDraft(
  context: QuizDraftContext,
): QuizDraft | null {
  if (!isValidDraftContext(context)) {
    return null;
  }

  const {
    slug,
    language,
    owner,
    questions,
    rules,
  } = context;

  function discard(): null {
    clearQuizDraft(
      slug,
      language,
      owner,
    );

    return null;
  }

  try {
    const rawDraft =
      window.localStorage.getItem(
        getDraftKey(
          slug,
          language,
          owner,
        ),
      );

    if (!rawDraft) {
      return null;
    }

    const parsed: unknown =
      JSON.parse(rawDraft);

    if (!isRecord(parsed)) {
      return discard();
    }

    // Validate the draft identity.

    if (
      parsed.version !== DRAFT_VERSION ||
      parsed.slug !== slug.trim() ||
      parsed.language !== language ||
      !isValidOwner(parsed.owner) ||
      !ownersMatch(parsed.owner, owner)
    ) {
      return discard();
    }

    // Reject expired drafts.

    if (!isValidSavedAt(parsed.savedAt)) {
      return discard();
    }

    // Validate the current questionnaire.

    const currentSignature =
      getQuizSignature(
        questions,
        rules,
      );

    if (
      parsed.signature !== currentSignature
    ) {
      return discard();
    }

    // Validate stored answers.

    if (!isRecord(parsed.answers)) {
      return discard();
    }

    const answers =
      sanitizeQuizAnswers(
        questions,
        parsed.answers as QuizAnswers,
      );

    const progress =
      getQuizProgress(
        questions,
        answers,
      );

    const currentQuestionIndex =
      normalizeQuestionIndex(
        typeof parsed.currentQuestionIndex === "number"
          ? parsed.currentQuestionIndex
          : 0,
        questions.length,
      );

    const step: QuizDraftStep =
      parsed.step === "review" &&
      progress.isComplete
        ? "review"
        : "questions";

    return {
      version: DRAFT_VERSION,
      slug: slug.trim(),
      language,
      owner,
      signature: currentSignature,
      answers,
      currentQuestionIndex,
      step,
      savedAt: parsed.savedAt,
    };

  } catch {
    return discard();
  }
}

// =========================================================
// TRANSFER GUEST DRAFT TO AUTHENTICATED USER
// =========================================================

export function transferGuestQuizDraft({
  slug,
  language,
  questions,
  rules,
  guestDraftId,
  userId,
  overwriteExisting = false,
}: TransferQuizDraftOptions): QuizDraftTransferResult {
  if (
    !isValidGuestDraftId(guestDraftId) ||
    !isValidUserId(userId)
  ) {
    return {
      status: "failed",
    };
  }

  const guestOwner: QuizDraftOwner = {
    type: "guest",
    draftId: guestDraftId,
  };

  const userOwner: QuizDraftOwner = {
    type: "user",
    userId,
  };

  const guestContext: QuizDraftContext = {
    slug,
    language,
    questions,
    rules,
    owner: guestOwner,
  };

  const userContext: QuizDraftContext = {
    slug,
    language,
    questions,
    rules,
    owner: userOwner,
  };

  if (
    !isValidDraftContext(guestContext) ||
    !isValidDraftContext(userContext)
  ) {
    return {
      status: "failed",
    };
  }

  // Read the anonymous draft.

  const guestDraft =
    loadQuizDraft(guestContext);

  if (!guestDraft) {
    return {
      status: "not_found",
    };
  }

  // Protect an existing authenticated draft.

  const existingDraft =
    loadQuizDraft(userContext);

  if (
    existingDraft &&
    !overwriteExisting
  ) {
    return {
      status: "conflict",
      existingDraft,
    };
  }

  // Write the destination before deleting
  // the anonymous source.

  const saved = saveQuizDraft({
    ...userContext,

    answers: guestDraft.answers,

    currentQuestionIndex:
      guestDraft.currentQuestionIndex,

    step: guestDraft.step,
  });

  if (!saved) {
    return {
      status: "failed",
    };
  }

  // Verify that the destination is readable.

  const transferredDraft =
    loadQuizDraft(userContext);

  if (!transferredDraft) {
    return {
      status: "failed",
    };
  }

  // Remove the source only after saving
  // and validating the destination.

  const sourceCleared = clearQuizDraft(
    slug,
    language,
    guestOwner,
  );

  return {
    status: "transferred",
    draft: transferredDraft,
    sourceCleared,
  };
}

// =========================================================
// CLEANUP EXPIRED DRAFTS
// =========================================================

export function cleanupExpiredQuizDrafts(): number {
  if (typeof window === "undefined") {
    return 0;
  }

  let removed = 0;

  try {
    const storage = window.localStorage;

    for (
      let index = storage.length - 1;
      index >= 0;
      index--
    ) {
      const key = storage.key(index);

      if (
        !key ||
        !key.startsWith(
          `${STORAGE_PREFIX}:`,
        )
      ) {
        continue;
      }

      try {
        const rawDraft =
          storage.getItem(key);

        if (!rawDraft) {
          storage.removeItem(key);
          removed++;
          continue;
        }

        const parsed: unknown =
          JSON.parse(rawDraft);

        if (
          !isRecord(parsed) ||
          parsed.version !== DRAFT_VERSION ||
          !isValidSavedAt(parsed.savedAt)
        ) {
          storage.removeItem(key);
          removed++;
        }

      } catch {
        storage.removeItem(key);
        removed++;
      }
    }
  } catch {
    return removed;
  }

  return removed;
}
