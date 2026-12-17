import {useTranslations} from "next-intl";
import {
  FITNESS_TOOLS,
} from "../constants/fitness-tools.constants";


// =========================================================
// FITNESS TOOLS HERO
// =========================================================

export default function FitnessToolsHero() {

  const t = useTranslations("FitnessTools.hero");

  const availableToolsCount = FITNESS_TOOLS.filter(
  (tool) => tool.available,
  ).length;  

  return (
    <section
      className="
        relative
        overflow-hidden
        bg-gradient-to-br
        from-white
        via-[#FFFDF4]
        to-[#E8F8EF]
      "
    >

      {/* DECORATIVE BACKGROUND */}

      <div
        aria-hidden="true"
        className="
          pointer-events-none
          absolute
          -right-24
          -top-24
          h-80
          w-80
          rounded-full
          bg-green-200/30
          blur-3xl
        "
      />

      <div
        aria-hidden="true"
        className="
          pointer-events-none
          absolute
          -bottom-24
          left-1/4
          h-64
          w-64
          rounded-full
          bg-yellow-200/30
          blur-3xl
        "
      />


      {/* HERO CONTENT */}

      <div className="relative mx-auto max-w-7xl px-4 py-14 sm:px-6 sm:py-20 lg:px-8">

        <div className="grid items-center gap-12 lg:grid-cols-[1.2fr_0.8fr]">

          {/* ===============================================
              LEFT CONTENT
          =============================================== */}

          <div className="space-y-6">

            {/* EYEBROW */}

            <div className="inline-flex items-center gap-2 rounded-full border border-green-200 bg-white/80 px-4 py-2">

              <span
                aria-hidden="true"
                className="h-2 w-2 rounded-full bg-green-600"
              />

              <span className="text-xs font-bold uppercase tracking-wider text-green-800">
                {t("eyebrow")}
              </span>

            </div>


            {/* TITLE */}

            <h1 className="max-w-3xl text-4xl font-extrabold leading-tight tracking-tight text-[#064E3B] sm:text-5xl lg:text-6xl">

              {t("title")}

              <span className="mt-2 block text-[#078DB2]">
                {t("highlight")}
              </span>

            </h1>


            {/* YELLOW ACCENT */}

            <div
              aria-hidden="true"
              className="h-1.5 w-20 rounded-full bg-[#FACC15]"
            />


            {/* DESCRIPTION */}

            <p className="max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              {t("description")}
            </p>


            {/* FEATURES */}

            <div className="flex flex-wrap gap-x-6 gap-y-3">

              {(
                [
                  "free",
                  "noAccount",
                  "instantResults",
                ] as const
              ).map((feature) => (

                <div
                  key={feature}
                  className="flex items-center gap-2 text-sm font-medium text-slate-700"
                >

                  <svg
                    aria-hidden="true"
                    xmlns="http://www.w3.org/2000/svg"
                    width="19"
                    height="19"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="shrink-0 text-green-600"
                  >
                    <circle cx="12" cy="12" r="10"/>
                    <path d="m9 12 2 2 4-4"/>
                  </svg>

                  {t(`features.${feature}`)}

                </div>

              ))}

            </div>


            {/* CTA */}

            <a
              href="#fitness-tools-list"
              className="
                inline-flex
                min-h-12
                items-center
                justify-center
                gap-3
                rounded-xl
                bg-green-700
                px-6
                py-3.5
                text-sm
                font-semibold
                text-white
                shadow-sm
                transition-colors
                hover:bg-green-800
                focus-visible:outline-none
                focus-visible:ring-2
                focus-visible:ring-green-600
                focus-visible:ring-offset-2
              "
            >

              {t("actions.exploreTools")}

              <svg
                aria-hidden="true"
                xmlns="http://www.w3.org/2000/svg"
                width="19"
                height="19"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M12 5v14"/>
                <path d="m19 12-7 7-7-7"/>
              </svg>

            </a>

          </div>


          {/* ===============================================
              RIGHT CONTENT
          =============================================== */}

          <div className="relative mx-auto w-full max-w-lg">

            <div
              aria-hidden="true"
              className="absolute inset-8 rounded-full bg-green-200/30 blur-3xl"
            />


            {/* OVERVIEW CARD */}

            <div className="relative space-y-5 rounded-3xl border border-white bg-white/90 p-5 shadow-xl shadow-green-900/5 sm:p-7">

              {/* CARD HEADER */}

              <div className="flex items-center gap-4">

                <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-green-50 text-green-700">

                  <svg
                    aria-hidden="true"
                    xmlns="http://www.w3.org/2000/svg"
                    width="28"
                    height="28"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <rect x="4" y="2" width="16" height="20" rx="2"/>
                    <path d="M8 6h8"/>
                    <path d="M8 10h2"/>
                    <path d="M14 10h2"/>
                    <path d="M8 14h2"/>
                    <path d="M14 14h2"/>
                    <path d="M8 18h2"/>
                    <path d="M14 18h2"/>
                  </svg>

                </div>

                <div className="min-w-0">

                  <h2 className="text-lg font-bold text-slate-900">
                    {t("overview.title")}
                  </h2>

                  <p className="mt-1 text-sm text-slate-500">
                    {t("overview.description")}
                  </p>

                </div>

              </div>


              {/* NUMBER OF TOOLS */}

              <div className="rounded-2xl border border-green-100 bg-green-50/60 p-5">

                <div className="flex items-center justify-between gap-4">

                  <div>

                    <p className="text-sm font-medium text-green-800">
                      {t("overview.availableTools")}
                    </p>

                    <p className="mt-2 text-5xl font-extrabold tabular-nums text-[#064E3B]">
                      {availableToolsCount}
                    </p>

                  </div>

                  <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full border border-green-200 bg-white text-green-700">

                    <svg
                      aria-hidden="true"
                      xmlns="http://www.w3.org/2000/svg"
                      width="32"
                      height="32"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="M3 12h4l3-8 4 16 3-8h4"/>
                    </svg>

                  </div>

                </div>

              </div>


              {/* TOOL CATEGORIES */}

              <div className="space-y-3">

                {/* BODY COMPOSITION */}

                <div className="flex items-center gap-3 rounded-xl border border-slate-200 p-3.5">

                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-green-50 text-green-700">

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
                      <rect x="3" y="3" width="18" height="18" rx="3"/>
                      <path d="M7 8a7 7 0 0 1 10 0"/>
                      <path d="m12 12 3-4"/>
                      <circle cx="12" cy="12" r="1"/>
                    </svg>

                  </div>

                  <div className="min-w-0 flex-1">

                    <p className="text-sm font-semibold text-slate-800">
                      {t("overview.bodyMetrics")}
                    </p>

                    <p className="mt-0.5 text-xs text-slate-500">
                      BMI
                    </p>

                  </div>

                </div>


                {/* ENERGY AND NUTRITION */}

                <div className="flex items-center gap-3 rounded-xl border border-slate-200 p-3.5">

                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-yellow-50 text-yellow-700">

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
                      <path d="M13 2 3 14h9l-1 8 10-12h-9l1-8Z"/>
                    </svg>

                  </div>

                  <div className="min-w-0 flex-1">

                    <p className="text-sm font-semibold text-slate-800">
                      {t("overview.energyNutrition")}
                    </p>

                    <p className="mt-0.5 text-xs text-slate-500">
                      BMR · TDEE · {t("overview.macros")}
                    </p>

                  </div>

                </div>


                {/* STRENGTH AND PERFORMANCE */}

                <div className="flex items-center gap-3 rounded-xl border border-slate-200 p-3.5">

                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-sky-50 text-[#078DB2]">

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
                      <path d="m6.5 6.5 11 11"/>
                      <path d="m21 21-1-1"/>
                      <path d="m3 3 1 1"/>
                      <path d="m18 22 4-4"/>
                      <path d="m2 6 4-4"/>
                      <path d="m3 10 7-7"/>
                      <path d="m14 21 7-7"/>
                    </svg>

                  </div>

                  <div className="min-w-0 flex-1">

                    <p className="text-sm font-semibold text-slate-800">
                      {t("overview.strengthPerformance")}
                    </p>

                    <p className="mt-0.5 text-xs text-slate-500">
                      1RM
                    </p>

                  </div>

                </div>

              </div>


              {/* PRIVACY NOTE */}

              <div className="flex items-start gap-2 rounded-xl bg-slate-50 p-3">

                <svg
                  aria-hidden="true"
                  xmlns="http://www.w3.org/2000/svg"
                  width="17"
                  height="17"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="mt-0.5 shrink-0 text-slate-500"
                >
                  <rect x="3" y="11" width="18" height="11" rx="2"/>
                  <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                </svg>

                <p className="text-xs leading-relaxed text-slate-500">
                  {t("overview.privacy")}
                </p>

              </div>

            </div>

          </div>

        </div>

      </div>


      {/* RWANDA COLORS */}

      <div
        aria-hidden="true"
        className="flex h-1.5"
      >

        <div className="flex-1 bg-[#007D36]"/>

        <div className="flex-1 bg-[#FACC15]"/>

        <div className="flex-1 bg-[#078DB2]"/>

      </div>

    </section>
  );
}