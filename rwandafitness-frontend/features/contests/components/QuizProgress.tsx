// features/contests/components/QuizProgress.tsx

"use client";

import {
  CheckCircle,
  Circle,
  CircleDot,
  ClipboardList,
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
  isQuizQuestionAnswered,
  type QuizAnswers,
} from "../utils/quiz.utils";

// =========================================================
// TYPES
// =========================================================

interface QuizProgressProps {
  questions: readonly Question[];
  answers: QuizAnswers;
  currentQuestionIndex: number;
  onQuestionSelect: (index: number) => void;
  disabled?: boolean;
  className?: string;
}

// =========================================================
// COMPONENT
// =========================================================

export default function QuizProgress({
  questions,
  answers,
  currentQuestionIndex,
  onQuestionSelect,
  disabled = false,
  className = "",
}: QuizProgressProps) {
  const t = useTranslations("Contests");
  const locale = useLocale();

  const progress = getQuizProgress(
    questions,
    answers,
  );

  const numberFormatter =
    new Intl.NumberFormat(locale);

  const percentageFormatter =
    new Intl.NumberFormat(locale, {
      style: "percent",
      maximumFractionDigits: 0,
    });

  const formattedPercentage =
    percentageFormatter.format(
      progress.percentage / 100,
    );

  const progressLabel = t("quiz.progress", {
    answered: progress.answeredQuestions,
    total: progress.totalQuestions,
  });

  return (
    <section
      aria-label={t("quiz.progressTitle")}
      className={`
        rounded-2xl
        border border-[#DCE9E0]
        bg-white
        p-4
        shadow-sm
        sm:p-6
        ${className}
      `}
    >
      {/* HEADER */}

      <div className="flex items-center gap-3">
        <div
          className="
            flex h-12 w-12 shrink-0
            items-center justify-center
            rounded-xl bg-[#E1F5E8]
            text-[#007D36]
          "
        >
          <ClipboardList
            size={24}
            aria-hidden="true"
          />
        </div>

        <div className="min-w-0 flex-1">
          <h2
            className="
              text-base font-bold
              text-[#003D24]
              sm:text-lg
            "
          >
            {t("quiz.progressTitle")}
          </h2>

          <p className="mt-1 text-sm text-[#52665B]">
            {progressLabel}
          </p>
        </div>

        <span
          className="
            shrink-0 text-2xl font-extrabold
            tabular-nums text-[#007D36]
            sm:text-3xl
          "
        >
          {formattedPercentage}
        </span>
      </div>

      {/* PROGRESS BAR */}

      <div
        role="progressbar"
        aria-label={t("quiz.progressTitle")}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress.percentage}
        aria-valuetext={progressLabel}
        className="
          mt-5 h-3 overflow-hidden
          rounded-full bg-[#E1F5E8]
        "
      >
        <div
          className="
            h-full rounded-full
            bg-[#007D36]
            transition-[width] duration-300
            ease-out
            motion-reduce:transition-none
          "
          style={{
            width: `${progress.percentage}%`,
          }}
        />
      </div>

      {/* QUESTION NAVIGATION */}

      {questions.length > 0 && (
        <nav
          aria-label={t("quiz.questionNavigation")}
          className="mt-5"
        >
          <div
            className="
              grid grid-cols-5 gap-2
              sm:grid-cols-8
              lg:grid-cols-10
            "
          >
            {questions.map((question, index) => {
              const isCurrent =
                index === currentQuestionIndex;

              const isAnswered =
                isQuizQuestionAnswered(
                  question,
                  answers,
                );

              const StatusIcon = isAnswered
                ? CheckCircle
                : isCurrent
                  ? CircleDot
                  : Circle;

              const statusLabel = isAnswered
                ? t("quiz.answered")
                : t("quiz.unansweredStatus");

              const questionLabel = t(
                "quiz.question",
                {
                  current: index + 1,
                  total: questions.length,
                },
              );

              const stateClasses = isCurrent
                ? `
                    border-[#007D36]
                    bg-[#007D36]
                    text-white
                    shadow-sm
                  `
                : isAnswered
                  ? `
                      border-[#B6DEC5]
                      bg-[#E1F5E8]
                      text-[#007D36]
                      hover:border-[#007D36]
                    `
                  : `
                      border-[#DCE9E0]
                      bg-white
                      text-[#52665B]
                      hover:border-[#007D36]
                      hover:bg-[#F3FAF6]
                    `;

              return (
                <button
                  key={question.id}
                  type="button"
                  disabled={disabled}
                  aria-current={
                    isCurrent
                      ? "step"
                      : undefined
                  }
                  aria-label={
                    `${questionLabel} — ${statusLabel}`
                  }
                  onClick={() =>
                    onQuestionSelect(index)
                  }
                  className={`
                    flex min-h-16 min-w-0
                    flex-col items-center
                    justify-center gap-1
                    rounded-xl border
                    px-1 py-2
                    transition-colors
                    focus-visible:outline-none
                    focus-visible:ring-2
                    focus-visible:ring-[#007D36]
                    focus-visible:ring-offset-2
                    disabled:cursor-not-allowed
                    disabled:opacity-60
                    ${stateClasses}
                  `}
                >
                  <span
                    className="
                      text-base font-bold
                      tabular-nums
                    "
                  >
                    {numberFormatter.format(
                      index + 1,
                    )}
                  </span>

                  <StatusIcon
                    size={15}
                    aria-hidden="true"
                  />
                </button>
              );
            })}
          </div>
        </nav>
      )}

      {/* LEGEND */}

      <div
        className="
          mt-5 flex flex-wrap
          items-center gap-x-4 gap-y-2
          text-xs text-[#52665B]
          sm:text-sm
        "
      >
        <div className="flex items-center gap-1.5">
          <CheckCircle
            size={15}
            className="text-[#007D36]"
            aria-hidden="true"
          />

          <span>
            {t("quiz.answered")}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <CircleDot
            size={15}
            className="text-[#007D36]"
            aria-hidden="true"
          />

          <span>
            {t("quiz.current")}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <Circle
            size={15}
            aria-hidden="true"
          />

          <span>
            {t("quiz.unansweredStatus")}
          </span>
        </div>
      </div>

      {/* REMAINING QUESTIONS */}

      {progress.totalQuestions > 0 && (
        <div
          className="
            mt-4 border-t
            border-[#E5EEE8] pt-4
          "
        >
          <p
            role="status"
            className={`
              text-sm font-medium
              ${
                progress.isComplete
                  ? "text-[#007D36]"
                  : "text-[#52665B]"
              }
            `}
          >
            {progress.isComplete
              ? t("quiz.allAnswered")
              : t("quiz.remainingQuestions", {
                  count:
                    progress.unansweredQuestions,
                })}
          </p>
        </div>
      )}
    </section>
  );
}