// features/contests/components/QuizReview.tsx

"use client";

import {
  AlertCircle,
  CheckCircle,
  Circle,
  ClipboardCheck,
  Info,
  Pencil,
} from "lucide-react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import type {
  Question,
} from "../types/contest.types";

import {
  getQuizProgress,
  getSelectedQuizChoice,
  type QuizAnswers,
} from "../utils/quiz.utils";

// =========================================================
// TYPES
// =========================================================

interface QuizReviewProps {
  questions: readonly Question[];
  answers: QuizAnswers;

  onEditQuestion: (
    index: number,
  ) => void;

  disabled?: boolean;
  className?: string;
}

// =========================================================
// COMPONENT
// =========================================================

export default function QuizReview({
  questions,
  answers,
  onEditQuestion,
  disabled = false,
  className = "",
}: QuizReviewProps) {
  const t = useTranslations("Contests");
  const locale = useLocale();

  // =======================================================
  // PROGRESS
  // =======================================================

  const progress = getQuizProgress(
    questions,
    answers,
  );

  const percentageFormatter =
    new Intl.NumberFormat(locale, {
      style: "percent",
      maximumFractionDigits: 0,
    });

  const formattedPercentage =
    percentageFormatter.format(
      progress.percentage / 100,
    );

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <section
      aria-label={t("quiz.reviewTitle")}
      className={`
        min-w-0 rounded-2xl
        border border-[#DCE9E0]
        bg-white p-4 shadow-sm
        sm:p-6 lg:p-8
        ${className}
      `}
    >
      {/* HEADER */}

      <div className="flex items-start gap-3">

        <div
          className="
            flex h-12 w-12 shrink-0
            items-center justify-center
            rounded-xl bg-[#E1F5E8]
            text-[#007D36]
            sm:h-14 sm:w-14
          "
        >
          <ClipboardCheck
            size={28}
            aria-hidden="true"
          />
        </div>

        <div className="min-w-0">

          <h2
            className="
              text-xl font-extrabold
              text-[#003D24]
              sm:text-2xl
            "
          >
            {t("quiz.reviewTitle")}
          </h2>

          <p
            className="
              mt-1 text-sm leading-relaxed
              text-[#52665B]
              sm:text-base
            "
          >
            {t("quiz.reviewDescription")}
          </p>

        </div>

      </div>

      {/* BRAND ACCENT */}

      <div
        aria-hidden="true"
        className="
          mt-4 h-1 w-12
          rounded-full bg-[#FFD21A]
        "
      />

      {/* PROGRESS SUMMARY */}

      <div
        role="status"
        className={`
          mt-5 flex items-center gap-3
          rounded-xl border p-4

          ${
            progress.isComplete
              ? `
                  border-[#B6DEC5]
                  bg-[#E1F5E8]
                  text-[#007D36]
                `
              : `
                  border-[#FFD21A]/40
                  bg-[#FFD21A]/10
                  text-[#785800]
                `
          }
        `}
      >
        {progress.isComplete ? (
          <CheckCircle
            size={25}
            className="shrink-0"
            aria-hidden="true"
          />
        ) : (
          <AlertCircle
            size={25}
            className="shrink-0"
            aria-hidden="true"
          />
        )}

        <div className="min-w-0 flex-1">

          <p className="text-sm font-bold sm:text-base">
            {t("quiz.progress", {
              answered:
                progress.answeredQuestions,
              total:
                progress.totalQuestions,
            })}
          </p>

          <p className="mt-1 text-xs sm:text-sm">
            {progress.isComplete
              ? t("quiz.allAnswered")
              : t("quiz.remainingQuestions", {
                  count:
                    progress.unansweredQuestions,
                })}
          </p>

        </div>

        <span
          className="
            shrink-0 text-xl font-extrabold
            tabular-nums sm:text-2xl
          "
        >
          {formattedPercentage}
        </span>

      </div>

      {/* EMPTY QUIZ */}

      {questions.length === 0 ? (
        <div
          role="alert"
          className="
            mt-5 flex items-start gap-3
            rounded-xl border
            border-[#FFD21A]/40
            bg-[#FFD21A]/10 p-4
            text-[#785800]
          "
        >
          <AlertCircle
            size={22}
            className="shrink-0"
            aria-hidden="true"
          />

          <p className="text-sm font-medium">
            {t("quiz.empty")}
          </p>

        </div>
      ) : (
        <>

          {/* ANSWERS LIST */}

          <ol className="mt-6 space-y-4">

            {questions.map((question, index) => {
              const selectedChoice =
                getSelectedQuizChoice(
                  question,
                  answers,
                );

              const isAnswered =
                selectedChoice !== undefined;

              const questionLabel =
                t("quiz.question", {
                  current: index + 1,
                  total: questions.length,
                });

              return (
                <li
                  key={question.id}
                  className={`
                    min-w-0 rounded-xl
                    border p-4 sm:p-5

                    ${
                      isAnswered
                        ? "border-[#DCE9E0]"
                        : "border-[#FFD21A]/50"
                    }
                  `}
                >
                  {/* QUESTION HEADER */}

                  <div
                    className="
                      flex flex-wrap
                      items-center
                      justify-between gap-3
                    "
                  >
                    <span
                      className="
                        text-xs font-bold
                        uppercase tracking-wider
                        text-[#007D36]
                        sm:text-sm
                      "
                    >
                      {questionLabel}
                    </span>

                    <button
                      type="button"
                      disabled={disabled}
                      aria-label={t(
                        "quiz.editQuestion",
                        {
                          number: index + 1,
                        },
                      )}
                      onClick={() =>
                        onEditQuestion(index)
                      }
                      className="
                        inline-flex min-h-10
                        items-center gap-2
                        rounded-lg border
                        border-[#DCE9E0]
                        bg-white px-3 py-2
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
                      "
                    >
                      <Pencil
                        size={15}
                        aria-hidden="true"
                      />

                      {t("quiz.editAnswer")}

                    </button>

                  </div>

                  {/* QUESTION TEXT */}

                  <h3
                    className="
                      mt-3 whitespace-pre-wrap
                      break-words
                      text-base font-bold
                      leading-relaxed
                      text-[#003D24]
                      sm:text-lg
                    "
                  >
                    {question.text}
                  </h3>

                  {/* QUESTION POINTS */}

                  <p
                    className="
                      mt-1 text-xs
                      text-[#52665B]
                    "
                  >
                    {t("quiz.points", {
                      count: question.points,
                    })}
                  </p>

                  {/* SELECTED ANSWER */}

                  {selectedChoice ? (
                    <div
                      className="
                        mt-4 flex items-start
                        gap-3 rounded-xl
                        border border-[#B6DEC5]
                        bg-[#E1F5E8] p-4
                      "
                    >
                      <CheckCircle
                        size={21}
                        className="
                          mt-0.5 shrink-0
                          text-[#007D36]
                        "
                        aria-hidden="true"
                      />

                      <div className="min-w-0">

                        <p
                          className="
                            text-xs font-semibold
                            text-[#007D36]
                          "
                        >
                          {t("quiz.yourAnswer")}
                        </p>

                        <p
                          className="
                            mt-1 whitespace-pre-wrap
                            break-words
                            text-sm font-medium
                            leading-relaxed
                            text-[#003D24]
                            sm:text-base
                          "
                        >
                          {selectedChoice.text}
                        </p>

                      </div>

                    </div>
                  ) : (
                    <div
                      className="
                        mt-4 flex items-start
                        gap-3 rounded-xl
                        border border-[#FFD21A]/40
                        bg-[#FFD21A]/10 p-4
                        text-[#785800]
                      "
                    >
                      <Circle
                        size={21}
                        className="shrink-0"
                        aria-hidden="true"
                      />

                      <p
                        className="
                          text-sm font-medium
                          leading-relaxed
                        "
                      >
                        {t("quiz.noAnswerSelected")}
                      </p>

                    </div>
                  )}

                </li>
              );
            })}

          </ol>

          {/* REVIEW NOTICE */}

          <div
            className="
              mt-6 flex items-start gap-3
              rounded-xl border
              border-[#DCE9E0]
              bg-[#F3FAF6] p-4
            "
          >
            <Info
              size={21}
              className="
                mt-0.5 shrink-0
                text-[#007D36]
              "
              aria-hidden="true"
            />

            <p
              className="
                text-sm leading-relaxed
                text-[#52665B]
              "
            >
              {t("quiz.reviewNotice")}
            </p>

          </div>

        </>
      )}

    </section>
  );
}