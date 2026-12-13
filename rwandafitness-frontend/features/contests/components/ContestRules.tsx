// features/contests/components/ContestRules.tsx

"use client";

import {
  FileText,
  ShieldCheck,
  AlertCircle,
} from "lucide-react";

import {useTranslations} from "next-intl";

// =========================================================
// TYPES
// =========================================================

interface ContestRulesProps {
  rules: string;
  compact?: boolean;
  className?: string;
}

// =========================================================
// COMPONENT
// =========================================================

export default function ContestRules({
  rules,
  compact = false,
  className = "",
}: ContestRulesProps) {
  const t = useTranslations("Contests");

  const hasRules = rules.trim().length > 0;

  // =======================================================
  // RENDER
  // =======================================================

  return (
    <section
      id="contest-rules"
      aria-labelledby="contest-rules-title"
      className={[
        "min-w-0 scroll-mt-28",
        "rounded-2xl border",
        "border-[#007D36]/10",
        "bg-white shadow-sm",
        compact ? "p-4 sm:p-5" : "p-5 sm:p-7",
        className,
      ].join(" ")}
    >

      {/* =================================================
          SECTION HEADER
      ================================================= */}

      <div className="flex items-start gap-4">

        <div
          className={[
            "flex h-12 w-12 shrink-0",
            "items-center justify-center",
            "rounded-xl bg-[#E1F5E8]",
            "text-[#007D36]",
          ].join(" ")}
        >
          <FileText
            size={26}
            strokeWidth={1.8}
            aria-hidden="true"
          />
        </div>

        <div className="min-w-0">

          <h2
            id="contest-rules-title"
            className={[
              "font-extrabold tracking-tight",
              "text-[#003D24]",
              compact
                ? "text-lg"
                : "text-xl sm:text-2xl",
            ].join(" ")}
          >
            {t("rules.title")}
          </h2>

          <p
            className={[
              "mt-1 text-sm",
              "leading-relaxed text-[#52665B]",
            ].join(" ")}
          >
            {t("rules.description")}
          </p>

        </div>

      </div>

      <div
        aria-hidden="true"
        className={[
          "mt-4 h-1 w-14",
          "rounded-full bg-[#007D36]",
        ].join(" ")}
      />

      {/* =================================================
          OFFICIAL RULES
      ================================================= */}

      {hasRules ? (
        <>

          <div
            className={[
              "mt-6 rounded-xl border",
              "border-[#007D36]/10",
              "bg-[#F3FAF6]",
              compact ? "p-4" : "p-5 sm:p-6",
            ].join(" ")}
          >
            <div
              className={[
                "whitespace-pre-wrap",
                "break-words",
                "text-[#17251E]",
                "leading-relaxed",
                compact
                  ? "text-sm"
                  : "text-sm sm:text-base",
              ].join(" ")}
            >
              {rules}
            </div>
          </div>

          {/* =============================================
              IMPORTANT NOTICE
          ============================================= */}

          <div
            className={[
              "mt-5 flex items-start gap-3",
              "rounded-xl border",
              "border-[#007D36]/10",
              "bg-[#E1F5E8] p-4",
            ].join(" ")}
          >
            <ShieldCheck
              size={23}
              className={[
                "mt-0.5 shrink-0",
                "text-[#007D36]",
              ].join(" ")}
              aria-hidden="true"
            />

            <p
              className={[
                "text-sm font-medium",
                "leading-relaxed text-[#003D24]",
              ].join(" ")}
            >
              {t("rules.required")}
            </p>

          </div>

        </>
      ) : (

        <div
          className={[
            "mt-6 flex items-start gap-3",
            "rounded-xl border",
            "border-[#FFD21A]/40",
            "bg-[#FFD21A]/10 p-5",
          ].join(" ")}
        >
          <AlertCircle
            size={23}
            className="shrink-0 text-[#785800]"
            aria-hidden="true"
          />

          <p
            className={[
              "text-sm font-medium",
              "leading-relaxed text-[#785800]",
            ].join(" ")}
          >
            {t("rules.unavailable")}
          </p>

        </div>
      )}

    </section>
  );
}