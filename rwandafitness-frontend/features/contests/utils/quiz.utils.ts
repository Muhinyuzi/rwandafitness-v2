// features/contests/utils/quiz.utils.ts

import type {
  Question,
  Choice,
} from "../types/contest.types";

import type {
  ContestAnswer,
  ContestSubmitPayload,
} from "../types/participation.types";

// =========================================================
// TYPES
// =========================================================

export type QuizAnswers = Readonly<
  Partial<Record<number, number>>
>;

export interface QuizProgressValue {
  totalQuestions: number;
  answeredQuestions: number;
  unansweredQuestions: number;
  percentage: number;
  isComplete: boolean;
}

// =========================================================
// ID VALIDATION
// =========================================================

function isValidId(value: unknown): value is number {
  return (
    typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value > 0
  );
}

// =========================================================
// QUESTION SORTING
// =========================================================

export function sortQuizQuestions(
  questions: readonly Question[],
): Question[] {
  return [...questions].sort(
    (first, second) =>
      first.display_order - second.display_order ||
      first.id - second.id,
  );
}

// =========================================================
// CHOICE SORTING
// =========================================================

export function sortQuizChoices(
  choices: readonly Choice[],
): Choice[] {
  return [...choices].sort(
    (first, second) =>
      first.display_order - second.display_order ||
      first.id - second.id,
  );
}

// =========================================================
// QUESTION LOOKUP
// =========================================================

export function findQuizQuestion(
  questions: readonly Question[],
  questionId: number,
): Question | undefined {
  if (!isValidId(questionId)) {
    return undefined;
  }

  return questions.find(
    (question) => question.id === questionId,
  );
}

// =========================================================
// CHOICE LOOKUP
// =========================================================

export function findQuizChoice(
  question: Question,
  choiceId: number,
): Choice | undefined {
  if (!isValidId(choiceId)) {
    return undefined;
  }

  return question.choices.find(
    (choice) => choice.id === choiceId,
  );
}

// =========================================================
// QUIZ STRUCTURE VALIDATION
// =========================================================

export function isValidQuiz(
  questions: readonly Question[],
): boolean {
  if (questions.length === 0) {
    return false;
  }

  const questionIds = new Set<number>();
  const choiceIds = new Set<number>();

  for (const question of questions) {
    if (
      !isValidId(question.id) ||
      questionIds.has(question.id)
    ) {
      return false;
    }

    questionIds.add(question.id);

    if (
      !question.text.trim() ||
      !Number.isSafeInteger(question.points) ||
      question.points <= 0 ||
      question.choices.length < 2
    ) {
      return false;
    }

    for (const choice of question.choices) {
      if (
        !isValidId(choice.id) ||
        choiceIds.has(choice.id) ||
        !choice.text.trim()
      ) {
        return false;
      }

      choiceIds.add(choice.id);
    }
  }

  return true;
}

// =========================================================
// ANSWER VALIDATION
// =========================================================

export function isValidQuizAnswer(
  questions: readonly Question[],
  questionId: number,
  choiceId: number,
): boolean {
  const question = findQuizQuestion(
    questions,
    questionId,
  );

  if (!question) {
    return false;
  }

  return (
    findQuizChoice(question, choiceId) !== undefined
  );
}

// =========================================================
// SELECTED CHOICE
// =========================================================

export function getSelectedQuizChoice(
  question: Question,
  answers: QuizAnswers,
): Choice | undefined {
  const choiceId = answers[question.id];

  if (!isValidId(choiceId)) {
    return undefined;
  }

  return findQuizChoice(
    question,
    choiceId,
  );
}

// =========================================================
// ANSWERED QUESTION
// =========================================================

export function isQuizQuestionAnswered(
  question: Question,
  answers: QuizAnswers,
): boolean {
  return (
    getSelectedQuizChoice(question, answers) !==
    undefined
  );
}

// =========================================================
// SANITIZE ANSWERS
// =========================================================

export function sanitizeQuizAnswers(
  questions: readonly Question[],
  answers: QuizAnswers,
): QuizAnswers {
  const sanitized: Partial<
    Record<number, number>
  > = {};

  for (const question of questions) {
    const selectedChoice = getSelectedQuizChoice(
      question,
      answers,
    );

    if (selectedChoice) {
      sanitized[question.id] = selectedChoice.id;
    }
  }

  return sanitized;
}

// =========================================================
// SET ANSWER
// =========================================================

export function setQuizAnswer(
  questions: readonly Question[],
  answers: QuizAnswers,
  questionId: number,
  choiceId: number,
): QuizAnswers {
  if (
    !isValidQuizAnswer(
      questions,
      questionId,
      choiceId,
    )
  ) {
    return answers;
  }

  if (answers[questionId] === choiceId) {
    return answers;
  }

  return {
    ...answers,
    [questionId]: choiceId,
  };
}

// =========================================================
// REMOVE ANSWER
// =========================================================

export function removeQuizAnswer(
  answers: QuizAnswers,
  questionId: number,
): QuizAnswers {
  if (
    !isValidId(questionId) ||
    answers[questionId] === undefined
  ) {
    return answers;
  }

  const updatedAnswers = {
    ...answers,
  };

  delete updatedAnswers[questionId];

  return updatedAnswers;
}

// =========================================================
// UNANSWERED QUESTIONS
// =========================================================

export function getUnansweredQuizQuestions(
  questions: readonly Question[],
  answers: QuizAnswers,
): Question[] {
  return sortQuizQuestions(questions).filter(
    (question) =>
      !isQuizQuestionAnswered(
        question,
        answers,
      ),
  );
}

// =========================================================
// FIRST UNANSWERED QUESTION
// =========================================================

export function getFirstUnansweredQuizQuestion(
  questions: readonly Question[],
  answers: QuizAnswers,
): Question | undefined {
  return getUnansweredQuizQuestions(
    questions,
    answers,
  )[0];
}

// =========================================================
// QUIZ PROGRESS
// =========================================================

export function getQuizProgress(
  questions: readonly Question[],
  answers: QuizAnswers,
): QuizProgressValue {
  const totalQuestions = questions.length;

  const answeredQuestions = questions.filter(
    (question) =>
      isQuizQuestionAnswered(
        question,
        answers,
      ),
  ).length;

  const unansweredQuestions =
    totalQuestions - answeredQuestions;

  const percentage =
    totalQuestions > 0
      ? Math.round(
          (answeredQuestions / totalQuestions) * 100,
        )
      : 0;

  return {
    totalQuestions,

    answeredQuestions,

    unansweredQuestions,

    percentage,

    isComplete:
      totalQuestions > 0 &&
      unansweredQuestions === 0,
  };
}

// =========================================================
// SUBMISSION AVAILABILITY
// =========================================================

export function canSubmitQuiz(
  questions: readonly Question[],
  answers: QuizAnswers,
  acceptedRules: boolean,
): boolean {
  if (!acceptedRules) {
    return false;
  }

  if (!isValidQuiz(questions)) {
    return false;
  }

  return getQuizProgress(
    questions,
    answers,
  ).isComplete;
}

// =========================================================
// BUILD ANSWER PAYLOAD
// =========================================================

export function buildQuizAnswers(
  questions: readonly Question[],
  answers: QuizAnswers,
): ContestAnswer[] {
  const result: ContestAnswer[] = [];

  for (const question of sortQuizQuestions(questions)) {
    const selectedChoice = getSelectedQuizChoice(
      question,
      answers,
    );

    if (!selectedChoice) {
      continue;
    }

    result.push({
      question_id: question.id,
      choice_id: selectedChoice.id,
    });
  }

  return result;
}

// =========================================================
// BUILD SUBMISSION PAYLOAD
// =========================================================

export function buildQuizSubmitPayload(
  questions: readonly Question[],
  answers: QuizAnswers,
  acceptedRules: boolean,
): ContestSubmitPayload | null {
  if (
    !canSubmitQuiz(
      questions,
      answers,
      acceptedRules,
    )
  ) {
    return null;
  }

  const submissionAnswers = buildQuizAnswers(
    questions,
    answers,
  );

  if (
    submissionAnswers.length !== questions.length
  ) {
    return null;
  }

  return {
    accepted_rules: true,

    answers: submissionAnswers,
  };
}