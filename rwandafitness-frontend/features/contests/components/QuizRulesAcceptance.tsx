// features/contests/components/QuizRulesAcceptance.tsx

"use client";

import {
  useId,
  useState,
} from "react";

import {
  AlertCircle,
  CheckCircle,
  ChevronDown,
  FileText,
  ShieldCheck,
} from "lucide-react";

import {useTranslations} from "next-intl";

import ContestRules from "./ContestRules";

// =========================================================
// TYPES
// =========================================================

interface QuizRulesAcceptanceProps {
  rules: string;
  acceptedRules: boolean;
  onAcceptedRulesChange: (
    accepted: boolean,
  ) => void;
  disabled?: boolean;
  className?: string;
}

// =========================================================
// COMPONENT
// =========================================================

export default function QuizRulesAcceptance({
  rules,
  acceptedRules,
  onAcceptedRulesChange,
  disabled = false,
  className = "",
}: QuizRulesAcceptanceProps) {
  const t = useTranslations("Contests");

  const componentId = useId();

  const titleId = `${componentId}-title`;
  const panelId = `${componentId}-panel`;
  const checkboxId = `${componentId}-accept`;
  const statusId = `${componentId}-status`;

  const [expanded, setExpanded] =
    useState(false);

  const hasRules = rules.trim().length > 0;

  const isAccepted =
    hasRules && acceptedRules;

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <section
      aria-labelledby={titleId}
      className={`
        min-w-0 rounded-2xl
        border border-[#DCE9E0]
        bg-white p-4 shadow-sm
        sm:p-6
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
          "
        >
          <ShieldCheck
            size={26}
            aria-hidden="true"
          />
        </div>

        <div className="min-w-0">

          <h2
            id={titleId}
            className="
              text-lg font-extrabold
              text-[#003D24]
              sm:text-xl
            "
          >
            {t("rules.acceptanceTitle")}
          </h2>

          <p
            className="
              mt-1 text-sm leading-relaxed
              text-[#52665B]
            "
          >
            {t("rules.acceptanceDescription")}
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

      {/* MISSING RULES */}

      {!hasRules ? (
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

          <div className="min-w-0">

            <p className="text-sm font-semibold">
              {t("rules.unavailable")}
            </p>

            <p className="mt-1 text-sm leading-relaxed">
              {t("rules.submissionBlocked")}
            </p>

          </div>
        </div>
      ) : (
        <>
          {/* RULES TOGGLE */}

          <button
            type="button"
            aria-expanded={expanded}
            aria-controls={panelId}
            onClick={() =>
              setExpanded((previous) => !previous)
            }
            className="
              mt-5 flex w-full
              items-center gap-3
              rounded-xl border
              border-[#DCE9E0]
              bg-[#F3FAF6]
              px-4 py-4 text-left
              text-sm font-semibold
              text-[#003D24]
              transition-colors
              hover:border-[#007D36]
              hover:bg-[#E1F5E8]
              focus-visible:outline-none
              focus-visible:ring-2
              focus-visible:ring-[#007D36]
              focus-visible:ring-offset-2
            "
          >
            <FileText
              size={21}
              className="shrink-0 text-[#007D36]"
              aria-hidden="true"
            />

            <span className="min-w-0 flex-1">
              {expanded
                ? t("rules.hideRules")
                : t("actions.readRules")}
            </span>

            <ChevronDown
              size={20}
              aria-hidden="true"
              className={`
                shrink-0 text-[#007D36]
                transition-transform duration-200
                motion-reduce:transition-none
                ${expanded ? "rotate-180" : ""}
              `}
            />

          </button>

          {/* OFFICIAL RULES PANEL */}

          <div
            id={panelId}
            hidden={!expanded}
            className="mt-3"
          >
            {expanded && (
              <ContestRules
                rules={rules}
                compact
                className="shadow-none"
              />
            )}
          </div>

          {/* ACCEPTANCE CHECKBOX */}

          <label
            htmlFor={checkboxId}
            className={`
              mt-5 flex items-start gap-3
              rounded-xl border-2 p-4
              transition-colors

              focus-within:ring-2
              focus-within:ring-[#007D36]
              focus-within:ring-offset-2

              ${
                disabled
                  ? "cursor-not-allowed opacity-70"
                  : "cursor-pointer"
              }

              ${
                isAccepted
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
                          : "hover:border-[#007D36]"
                      }
                    `
              }
            `}
          >
            <input
              id={checkboxId}
              type="checkbox"
              checked={isAccepted}
              disabled={disabled}
              required
              aria-describedby={statusId}
              onChange={(event) =>
                onAcceptedRulesChange(
                  event.target.checked,
                )
              }
              className="
                mt-0.5 h-5 w-5 shrink-0
                cursor-inherit
                accent-[#007D36]
              "
            />

            <span
              className="
                min-w-0 text-sm
                font-semibold leading-relaxed
                text-[#003D24]
                sm:text-base
              "
            >
              {t("rules.accept")}
            </span>

          </label>

          {/* ACCEPTANCE STATUS */}

          <div
            id={statusId}
            role="status"
            className="
              mt-4 border-t
              border-[#E5EEE8] pt-4
            "
          >
            {isAccepted ? (
              <div
                className="
                  flex items-start gap-2
                  text-sm font-medium
                  text-[#007D36]
                "
              >
                <CheckCircle
                  size={18}
                  className="mt-0.5 shrink-0"
                  aria-hidden="true"
                />

                <span>
                  {t("rules.accepted")}
                </span>

              </div>
            ) : (
              <div
                className="
                  flex items-start gap-2
                  text-sm text-[#785800]
                "
              >
                <AlertCircle
                  size={18}
                  className="mt-0.5 shrink-0"
                  aria-hidden="true"
                />

                <span>
                  {t("rules.required")}
                </span>

              </div>
            )}
          </div>

        </>
      )}
    </section>
  );
}