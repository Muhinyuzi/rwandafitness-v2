import {useTranslations} from "next-intl";
import type {ReactNode} from "react";

import {Link} from "@/i18n/navigation";

import {
  FITNESS_TOOLS,
} from "../constants/fitness-tools.constants";

import type {
  FitnessToolId,
} from "../types/fitness-tools.types";


// =========================================================
// TYPES
// =========================================================

interface ToolPresentation {
  translationKey: "bmi" | "bmr" | "tdee" | "macros" | "oneRepMax";
  icon: ReactNode;
  iconClassName: string;
  accentClassName: string;
}


// =========================================================
// ICON COMPONENT
// =========================================================

function ToolIcon({
  children,
}: {
  children: ReactNode;
}) {

  return (
    <svg
      aria-hidden="true"
      xmlns="http://www.w3.org/2000/svg"
      width="30"
      height="30"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {children}
    </svg>
  );
}


// =========================================================
// TOOL PRESENTATION
// =========================================================

const TOOL_PRESENTATION: Record<
  FitnessToolId,
  ToolPresentation
> = {

  bmi: {

    translationKey: "bmi",

    iconClassName: "bg-green-50 text-green-700",

    accentClassName: "bg-[#007D36]",

    icon: (
      <ToolIcon>
        <rect x="3" y="3" width="18" height="18" rx="3"/>
        <path d="M7 8a7 7 0 0 1 10 0"/>
        <path d="m12 12 3-4"/>
        <circle cx="12" cy="12" r="1"/>
      </ToolIcon>
    ),

  },

  bmr: {

    translationKey: "bmr",

    iconClassName: "bg-orange-50 text-orange-600",

    accentClassName: "bg-orange-500",

    icon: (
      <ToolIcon>
        <path d="M12 22c4.4 0 7-3.1 7-7 0-3-1.5-5-4-7-.2 2-1.3 3-2 3-1-4-3-7-5-9 .5 4-1 6-3 9-1 1.5-2 3-2 5 0 3.5 3.5 6 9 6Z"/>
      </ToolIcon>
    ),

  },

  tdee: {

    translationKey: "tdee",

    iconClassName: "bg-yellow-50 text-yellow-700",

    accentClassName: "bg-[#FACC15]",

    icon: (
      <ToolIcon>
        <path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z"/>
      </ToolIcon>
    ),

  },

  macros: {

    translationKey: "macros",

    iconClassName: "bg-sky-50 text-[#078DB2]",

    accentClassName: "bg-[#078DB2]",

    icon: (
      <ToolIcon>
        <path d="M21.2 15.89A10 10 0 1 1 8.11 2.8"/>
        <path d="M22 12A10 10 0 0 0 12 2v10Z"/>
      </ToolIcon>
    ),

  },

  "one-rep-max": {

    translationKey: "oneRepMax",

    iconClassName: "bg-indigo-50 text-indigo-700",

    accentClassName: "bg-indigo-600",

    icon: (
      <ToolIcon>
        <path d="m6.5 6.5 11 11"/>
        <path d="m21 21-1-1"/>
        <path d="m3 3 1 1"/>
        <path d="m18 22 4-4"/>
        <path d="m2 6 4-4"/>
        <path d="m3 10 7-7"/>
        <path d="m14 21 7-7"/>
      </ToolIcon>
    ),

  },

};


// =========================================================
// FITNESS TOOLS LIST
// =========================================================

export default function FitnessToolsList() {

  const t = useTranslations("FitnessTools.list");

  const tools = [...FITNESS_TOOLS].sort(
    (a, b) => a.displayOrder - b.displayOrder,
  );


  return (
    <section
      id="fitness-tools-list"
      aria-labelledby="fitness-tools-list-title"
      className="scroll-mt-24 bg-slate-50"
    >

      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 sm:py-20 lg:px-8">

        {/* =================================================
            SECTION HEADER
        ================================================= */}

        <div className="mb-10 max-w-3xl space-y-4">

          <p className="text-xs font-bold uppercase tracking-wider text-green-700">
            {t("eyebrow")}
          </p>

          <h2
            id="fitness-tools-list-title"
            className="text-3xl font-extrabold tracking-tight text-[#064E3B] sm:text-4xl"
          >
            {t("title")}
          </h2>

          <div
            aria-hidden="true"
            className="h-1.5 w-16 rounded-full bg-[#FACC15]"
          />

          <p className="text-base leading-relaxed text-slate-600">
            {t("description")}
          </p>

        </div>


        {/* =================================================
            CALCULATOR CARDS
        ================================================= */}

        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">

          {tools.map((tool) => {

            const presentation =
              TOOL_PRESENTATION[tool.id];

            const key = presentation.translationKey;

            return (

              <article
                key={tool.id}
                className={`
                  group
                  relative
                  flex
                  h-full
                  flex-col
                  overflow-hidden
                  rounded-2xl
                  border
                  border-slate-200
                  bg-white
                  shadow-sm
                  transition-all
                  duration-200

                  ${
                    tool.available
                      ? "hover:-translate-y-1 hover:border-green-200 hover:shadow-lg"
                      : ""
                  }
                `}
              >

                {/* TOP ACCENT */}

                <div
                  aria-hidden="true"
                  className={`h-1 ${presentation.accentClassName}`}
                />


                {/* CARD CONTENT */}

                <div className="flex flex-1 flex-col gap-5 p-6">

                  {/* ICON AND AVAILABILITY */}

                  <div className="flex items-start justify-between gap-3">

                    <div
                      className={`
                        flex
                        h-16
                        w-16
                        shrink-0
                        items-center
                        justify-center
                        rounded-2xl
                        ${presentation.iconClassName}
                      `}
                    >
                      {presentation.icon}
                    </div>

                    <span
                      className={`
                        rounded-full
                        px-3
                        py-1.5
                        text-xs
                        font-semibold

                        ${
                          tool.available
                            ? "bg-green-50 text-green-700"
                            : "bg-slate-100 text-slate-500"
                        }
                      `}
                    >
                      {tool.available
                        ? t("status.free")
                        : t("status.comingSoon")}
                    </span>

                  </div>


                  {/* CATEGORY AND TITLE */}

                  <div className="space-y-2">

                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      {t(`tools.${key}.category`)}
                    </p>

                    <h3 className="text-xl font-bold text-slate-900">
                      {t(`tools.${key}.title`)}
                    </h3>

                  </div>


                  {/* DESCRIPTION */}

                  <p className="flex-1 text-sm leading-relaxed text-slate-600">
                    {t(`tools.${key}.description`)}
                  </p>


                  {/* FEATURES */}

                  <ul className="space-y-2.5">

                    {(
                      [
                        "feature1",
                        "feature2",
                        "feature3",
                      ] as const
                    ).map((feature) => (

                      <li
                        key={feature}
                        className="flex items-start gap-2 text-sm text-slate-600"
                      >

                        <svg
                          aria-hidden="true"
                          xmlns="http://www.w3.org/2000/svg"
                          width="17"
                          height="17"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          className="mt-0.5 shrink-0 text-green-600"
                        >
                          <path d="m5 12 4 4L19 6"/>
                        </svg>

                        <span>
                          {t(`tools.${key}.${feature}`)}
                        </span>

                      </li>

                    ))}

                  </ul>


                  {/* CARD ACTION */}

                  <div className="mt-auto border-t border-slate-100 pt-5">

                    {tool.available ? (

                      <Link
                        href={`/fitness-tools/${tool.slug}`}
                        aria-label={t("actions.openTool", {
                          tool: t(`tools.${key}.title`),
                        })}
                        className="
                          inline-flex
                          min-h-12
                          w-full
                          items-center
                          justify-center
                          gap-3
                          rounded-xl
                          bg-green-700
                          px-5
                          py-3
                          text-sm
                          font-semibold
                          text-white
                          transition-colors
                          hover:bg-green-800
                          focus-visible:outline-none
                          focus-visible:ring-2
                          focus-visible:ring-green-600
                          focus-visible:ring-offset-2
                        "
                      >

                        {t("actions.useCalculator")}

                        <svg
                          aria-hidden="true"
                          xmlns="http://www.w3.org/2000/svg"
                          width="18"
                          height="18"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          className="transition-transform group-hover:translate-x-1"
                        >
                          <path d="M5 12h14"/>
                          <path d="m12 5 7 7-7 7"/>
                        </svg>

                      </Link>

                    ) : (

                      <div
                        className="
                          flex
                          min-h-12
                          items-center
                          justify-center
                          gap-2
                          rounded-xl
                          border
                          border-slate-200
                          bg-slate-100
                          px-5
                          py-3
                          text-sm
                          font-semibold
                          text-slate-500
                        "
                      >

                        <svg
                          aria-hidden="true"
                          xmlns="http://www.w3.org/2000/svg"
                          width="18"
                          height="18"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <circle cx="12" cy="12" r="10"/>
                          <path d="M12 6v6l4 2"/>
                        </svg>

                        {t("status.comingSoon")}

                      </div>

                    )}

                  </div>

                </div>

              </article>

            );

          })}

        </div>


        {/* =================================================
            EDUCATIONAL DISCLAIMER
        ================================================= */}

        <aside className="mt-10 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">

          <div className="flex items-start gap-4">

            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-slate-600">

              <svg
                aria-hidden="true"
                xmlns="http://www.w3.org/2000/svg"
                width="21"
                height="21"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="12" cy="12" r="10"/>
                <path d="M12 11v5"/>
                <path d="M12 8h.01"/>
              </svg>

            </div>

            <div className="min-w-0 space-y-2">

              <h3 className="font-semibold text-slate-800">
                {t("disclaimer.title")}
              </h3>

              <p className="text-sm leading-relaxed text-slate-600">
                {t("disclaimer.description")}
              </p>

            </div>

          </div>

        </aside>

      </div>

    </section>
  );
}