// features/contests/components/QuizQuestion.tsx

"use client";

import {
  useId,
  useState,
} from "react";

import {
  CheckCircle,
  Circle,
  ImageOff,
  Star,
} from "lucide-react";

import {
  useLocale,
  useTranslations,
} from "next-intl";

import type {
  Question,
} from "../types/contest.types";

import {
  sortQuizChoices,
} from "../utils/quiz.utils";

// =========================================================
// TYPES
// =========================================================

interface QuizQuestionProps {
  question: Question;
  currentQuestionIndex: number;
  totalQuestions: number;
  selectedChoiceId: number | null;

  onSelectAnswer: (
    questionId: number,
    choiceId: number,
  ) => void;

  disabled?: boolean;
  className?: string;
}

// =========================================================
// CHOICE LABEL
// =========================================================

function getChoiceLabel(index: number): string {
  let value = index + 1;
  let label = "";

  while (value > 0) {
    value -= 1;

    label =
      String.fromCharCode(
        65 + (value % 26),
      ) + label;

    value = Math.floor(value / 26);
  }

  return label;
}

// =========================================================
// QUESTION IMAGE
// =========================================================

function QuestionImage({
  src,
  alt,
  unavailableLabel,
}: {
  src: string;
  alt: string;
  unavailableLabel: string;
}) {
  const [failed, setFailed] =
    useState(false);

  if (failed) {
    return (
      <div
        className="
          flex min-h-40 flex-col
          items-center justify-center
          gap-2 rounded-xl
          border border-[#DCE9E0]
          bg-[#F3FAF6] p-6
          text-[#52665B]
        "
      >
        <ImageOff
          size={30}
          aria-hidden="true"
        />

        <span className="text-sm">
          {unavailableLabel}
        </span>
      </div>
    );
  }

  return (
    <div
      className="
        overflow-hidden rounded-xl
        border border-[#DCE9E0]
        bg-[#F3FAF6]
      "
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={src}
        alt={alt}
        loading="eager"
        onError={() => setFailed(true)}
        className="
          max-h-[420px] w-full
          object-contain
        "
      />
    </div>
  );
}

// =========================================================
// COMPONENT
// =========================================================

export default function QuizQuestion({
  question,
  currentQuestionIndex,
  totalQuestions,
  selectedChoiceId,
  onSelectAnswer,
  disabled = false,
  className = "",
}: QuizQuestionProps) {
  const t = useTranslations("Contests");
  const locale = useLocale();

  const groupId = useId();

  const questionTitleId =
    `${groupId}-title`;

  const instructionId =
    `${groupId}-instruction`;

  const choices = sortQuizChoices(
    question.choices,
  );

  const hasSelectedAnswer =
    choices.some(
      (choice) =>
        choice.id === selectedChoiceId,
    );

  const numberFormatter =
    new Intl.NumberFormat(locale);

  return (
    <section
      aria-labelledby={questionTitleId}
      className={`
        rounded-2xl
        border border-[#DCE9E0]
        bg-white p-4 shadow-sm
        sm:p-6 lg:p-8
        ${className}
      `}
    >
      {/* QUESTION HEADER */}

      <div
        className="
          flex flex-wrap items-center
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
          {t("quiz.question", {
            current:
              currentQuestionIndex + 1,
            total: totalQuestions,
          })}
        </span>

        <div
          className="
            inline-flex items-center
            gap-1.5 rounded-lg
            bg-[#E1F5E8]
            px-3 py-2
            text-sm font-semibold
            text-[#007D36]
          "
        >
          <Star
            size={16}
            aria-hidden="true"
          />

          <span>
            {t("quiz.points", {
              count: question.points,
            })}
          </span>
        </div>
      </div>

      {/* BRAND ACCENT */}

      <div
        aria-hidden="true"
        className="
          mt-5 h-1 w-12
          rounded-full bg-[#FFD21A]
        "
      />

      {/* QUESTION TEXT */}

      <h2
        id={questionTitleId}
        className="
          mt-4 whitespace-pre-wrap
          break-words
          text-xl font-bold
          leading-relaxed
          text-[#003D24]
          sm:text-2xl
        "
      >
        {question.text}
      </h2>

      {/* OPTIONAL QUESTION IMAGE */}

      {question.image && (
        <div className="mt-5">
          <QuestionImage
            key={`${question.id}:${question.image}`}
            src={question.image}
            alt={t("quiz.questionImage", {
              number:
                numberFormatter.format(
                  currentQuestionIndex + 1,
                ),
            })}
            unavailableLabel={
              t("quiz.imageUnavailable")
            }
          />
        </div>
      )}

      {/* ANSWER INSTRUCTION */}

      <p
        id={instructionId}
        className="
          mt-5 text-sm
          text-[#52665B]
          sm:text-base
        "
      >
        {t("quiz.selectAnswer")}
      </p>

      {/* ANSWER CHOICES */}

      <fieldset
        disabled={disabled}
        aria-labelledby={questionTitleId}
        aria-describedby={instructionId}
        className="mt-4 min-w-0 space-y-3"
      >
        {choices.map((choice, index) => {
          const isSelected =
            choice.id === selectedChoiceId;

          const inputId =
            `${groupId}-choice-${choice.id}`;

          return (
            <label
              key={choice.id}
              htmlFor={inputId}
              className={`
                relative flex min-h-[72px]
                items-center gap-3
                rounded-xl border-2
                p-3 transition-colors
                sm:gap-4 sm:p-4

                focus-within:ring-2
                focus-within:ring-[#007D36]
                focus-within:ring-offset-2

                ${
                  disabled
                    ? "cursor-not-allowed opacity-70"
                    : "cursor-pointer"
                }

                ${
                  isSelected
                    ? `
                        border-[#007D36]
                        bg-[#E1F5E8]
                      `
                    : `
                        border-[#DCE9E0]
                        bg-white
                        ${
                          disabled
                            ? ""
                            : `
                                hover:border-[#007D36]
                                hover:bg-[#F3FAF6]
                              `
                        }
                      `
                }
              `}
            >
              {/* NATIVE RADIO INPUT */}

              <input
                id={inputId}
                type="radio"
                name={`${groupId}-answer`}
                value={choice.id}
                checked={isSelected}
                onChange={() =>
                  onSelectAnswer(
                    question.id,
                    choice.id,
                  )
                }
                className="sr-only"
              />

              {/* CHOICE LETTER */}

              <span
                aria-hidden="true"
                className={`
                  flex h-10 w-10 shrink-0
                  items-center justify-center
                  rounded-lg text-sm
                  font-bold sm:h-11 sm:w-11

                  ${
                    isSelected
                      ? "bg-[#007D36] text-white"
                      : "bg-[#F3FAF6] text-[#52665B]"
                  }
                `}
              >
                {getChoiceLabel(index)}
              </span>

              {/* CHOICE TEXT */}

              <span
                className={`
                  min-w-0 flex-1
                  whitespace-pre-wrap
                  break-words
                  text-sm font-medium
                  leading-relaxed
                  sm:text-base

                  ${
                    isSelected
                      ? "text-[#003D24]"
                      : "text-[#17251E]"
                  }
                `}
              >
                {choice.text}
              </span>

              {/* SELECTION INDICATOR */}

              <span
                aria-hidden="true"
                className="shrink-0"
              >
                {isSelected ? (
                  <CheckCircle
                    size={23}
                    className="text-[#007D36]"
                  />
                ) : (
                  <Circle
                    size={23}
                    className="text-[#A6B8AC]"
                  />
                )}
              </span>
            </label>
          );
        })}
      </fieldset>

      {/* SELECTION STATUS */}

      <div
        role="status"
        className="
          mt-5 border-t
          border-[#E5EEE8] pt-4
        "
      >
        {hasSelectedAnswer ? (
          <div
            className="
              flex items-center gap-2
              text-sm font-medium
              text-[#007D36]
            "
          >
            <CheckCircle
              size={17}
              aria-hidden="true"
            />

            <span>
              {t("quiz.answerSelected")}
            </span>
          </div>
        ) : (
          <div
            className="
              flex items-center gap-2
              text-sm text-[#52665B]
            "
          >
            <Circle
              size={17}
              aria-hidden="true"
            />

            <span>
              {t("quiz.noAnswerSelected")}
            </span>
          </div>
        )}
      </div>
    </section>
  );
}