// features/contests/components/ContestHowItWorks.tsx

"use client";

import {
  Trophy,
  LayoutGrid,
  BookOpen,
  ClipboardList,
  Send,
  Target,
  Award,
  Gift,
  ShieldCheck,
  CircleHelp,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
} from "lucide-react";

import {useTranslations} from "next-intl";

import {Link} from "@/i18n/navigation";


// =========================================================
// CONFIGURATION
// =========================================================

const STEPS = [
  {
    key: "explore",
    icon: LayoutGrid,
  },
  {
    key: "rules",
    icon: BookOpen,
  },
  {
    key: "quiz",
    icon: ClipboardList,
  },
  {
    key: "submit",
    icon: Send,
  },
  {
    key: "qualify",
    icon: Target,
  },
  {
    key: "winners",
    icon: Trophy,
  },
] as const;


const PRINCIPLES = [
  "freeParticipation",
  "noPurchase",
  "educational",
  "fairSelection",
  "officialResults",
  "sponsoredPrizes",
] as const;


const FAQ_ITEMS = [
  "free",
  "account",
  "eligibility",
  "multipleEntries",
  "selection",
  "results",
  "prizes",
  "delivery",
  "cancellation",
] as const;


// =========================================================
// MAIN COMPONENT
// =========================================================

export default function ContestHowItWorks() {

  const t = useTranslations("Contests.howItWorks");


  return (
    <div className="space-y-8 sm:space-y-10">

      {/* =================================================
          HERO
      ================================================= */}

      <section
        className={[
          "relative overflow-hidden",
          "rounded-3xl border",
          "border-[#007D36]/10",
          "bg-gradient-to-br",
          "from-[#003D24] to-[#007D36]",
          "px-6 py-10",
          "text-white",
          "sm:px-10 sm:py-14",
          "lg:px-14 lg:py-16",
        ].join(" ")}
      >

        <div
          aria-hidden="true"
          className={[
            "pointer-events-none absolute",
            "-right-16 -top-16",
            "h-64 w-64 rounded-full",
            "bg-white/5",
          ].join(" ")}
        />

        <div
          aria-hidden="true"
          className={[
            "pointer-events-none absolute",
            "-bottom-24 -right-10",
            "h-80 w-80 rounded-full",
            "border-[40px] border-white/5",
          ].join(" ")}
        />

        <div className="relative z-10 max-w-3xl">

          <div
            className={[
              "mb-5 inline-flex items-center",
              "gap-2 rounded-full",
              "bg-[#FFD21A]/15",
              "px-4 py-2",
              "text-sm font-bold",
              "text-[#FFD21A]",
            ].join(" ")}
          >
            <Trophy size={17} aria-hidden="true"/>

            {t("hero.badge")}
          </div>

          <h1
            className={[
              "text-3xl font-extrabold",
              "tracking-tight",
              "sm:text-4xl lg:text-5xl",
            ].join(" ")}
          >
            {t("hero.title")}
          </h1>

          <p
            className={[
              "mt-5 max-w-2xl",
              "text-base leading-relaxed",
              "text-white/85 sm:text-lg",
            ].join(" ")}
          >
            {t("hero.description")}
          </p>

          <p
            className={[
              "mt-5 text-sm font-bold",
              "tracking-wide text-[#FFD21A]",
            ].join(" ")}
          >
            {t("hero.slogan")}
          </p>

          <div className="mt-8 flex flex-wrap gap-3">

            <Link
              href="/contests"
              className={[
                "inline-flex items-center",
                "justify-center gap-2",
                "rounded-xl bg-[#FFD21A]",
                "px-5 py-3",
                "text-sm font-bold text-[#003D24]",
                "transition-colors",
                "hover:bg-[#F5C400]",
                "focus-visible:outline-2",
                "focus-visible:outline-offset-4",
                "focus-visible:outline-white",
              ].join(" ")}
            >
              {t("actions.exploreContests")}

              <ArrowRight size={18} aria-hidden="true"/>
            </Link>

            <Link
              href="/contests/winners"
              className={[
                "inline-flex items-center",
                "justify-center gap-2",
                "rounded-xl border",
                "border-white/30",
                "bg-white/10",
                "px-5 py-3",
                "text-sm font-bold text-white",
                "transition-colors",
                "hover:bg-white/20",
                "focus-visible:outline-2",
                "focus-visible:outline-offset-4",
                "focus-visible:outline-white",
              ].join(" ")}
            >
              <Award size={18} aria-hidden="true"/>

              {t("actions.viewWinners")}
            </Link>

          </div>

        </div>

      </section>


      {/* =================================================
          PARTICIPATION STEPS
      ================================================= */}

      <section
        aria-labelledby="contest-steps-heading"
        className={[
          "rounded-2xl border",
          "border-[#007D36]/10",
          "bg-white p-5 shadow-sm",
          "sm:p-8",
        ].join(" ")}
      >

        <div className="mb-8">

          <div className="flex items-start gap-3">

            <div
              className={[
                "flex h-12 w-12 shrink-0",
                "items-center justify-center",
                "rounded-xl bg-[#FFD21A]/20",
                "text-[#007D36]",
              ].join(" ")}
            >
              <ClipboardList size={24} aria-hidden="true"/>
            </div>

            <div>

              <h2
                id="contest-steps-heading"
                className="text-2xl font-extrabold text-[#003D24]"
              >
                {t("steps.title")}
              </h2>

              <p className="mt-1 leading-relaxed text-[#52665B]">
                {t("steps.description")}
              </p>

            </div>

          </div>

          <div className="mt-5 h-1 w-16 rounded-full bg-[#FFD21A]"/>

        </div>

        <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">

          {STEPS.map((step, index) => {

            const Icon = step.icon;

            return (
              <li
                key={step.key}
                className={[
                  "relative rounded-2xl border",
                  "border-[#007D36]/10",
                  "bg-[#F3FAF6]",
                  "p-5 sm:p-6",
                  "transition-shadow",
                  "hover:shadow-md",
                ].join(" ")}
              >

                <div className="mb-5 flex items-center justify-between">

                  <div
                    className={[
                      "flex h-12 w-12",
                      "items-center justify-center",
                      "rounded-xl bg-white",
                      "text-[#007D36]",
                      "shadow-sm",
                    ].join(" ")}
                  >
                    <Icon size={24} aria-hidden="true"/>
                  </div>

                  <span
                    className={[
                      "flex h-8 w-8",
                      "items-center justify-center",
                      "rounded-full bg-[#FFD21A]",
                      "text-sm font-extrabold",
                      "text-[#003D24]",
                    ].join(" ")}
                  >
                    {index + 1}
                  </span>

                </div>

                <h3 className="text-lg font-bold text-[#003D24]">
                  {t(`steps.items.${step.key}.title`)}
                </h3>

                <p className="mt-3 text-sm leading-relaxed text-[#52665B]">
                  {t(`steps.items.${step.key}.description`)}
                </p>

              </li>
            );
          })}

        </ol>

      </section>


      {/* =================================================
          CONTEST PRINCIPLES
      ================================================= */}

      <section
        aria-labelledby="contest-principles-heading"
        className={[
          "rounded-2xl border",
          "border-[#007D36]/10",
          "bg-white p-5 shadow-sm",
          "sm:p-8",
        ].join(" ")}
      >

        <div className="mb-6 flex items-start gap-3">

          <div
            className={[
              "flex h-12 w-12 shrink-0",
              "items-center justify-center",
              "rounded-xl bg-[#E3F4E9]",
              "text-[#007D36]",
            ].join(" ")}
          >
            <ShieldCheck size={25} aria-hidden="true"/>
          </div>

          <div>

            <h2
              id="contest-principles-heading"
              className="text-2xl font-extrabold text-[#003D24]"
            >
              {t("principles.title")}
            </h2>

            <p className="mt-1 leading-relaxed text-[#52665B]">
              {t("principles.description")}
            </p>

          </div>

        </div>

        <ul className="grid gap-4 sm:grid-cols-2">

          {PRINCIPLES.map((principle) => (

            <li
              key={principle}
              className={[
                "flex items-start gap-3",
                "rounded-xl border",
                "border-[#007D36]/10",
                "bg-[#F3FAF6]",
                "p-4",
              ].join(" ")}
            >

              <CheckCircle2
                size={21}
                className="mt-0.5 shrink-0 text-[#007D36]"
                aria-hidden="true"
              />

              <div>

                <h3 className="font-bold text-[#003D24]">
                  {t(`principles.items.${principle}.title`)}
                </h3>

                <p className="mt-1 text-sm leading-relaxed text-[#52665B]">
                  {t(`principles.items.${principle}.description`)}
                </p>

              </div>

            </li>

          ))}

        </ul>

      </section>


      {/* =================================================
          WINNER SELECTION
      ================================================= */}

      <section
        aria-labelledby="winner-selection-heading"
        className={[
          "rounded-2xl border",
          "border-[#007D36]/10",
          "bg-gradient-to-br",
          "from-white to-[#E3F4E9]",
          "p-5 shadow-sm sm:p-8",
        ].join(" ")}
      >

        <div className="flex flex-col gap-5 sm:flex-row">

          <div
            className={[
              "flex h-16 w-16 shrink-0",
              "items-center justify-center",
              "rounded-2xl bg-[#FFD21A]",
              "text-[#003D24]",
            ].join(" ")}
          >
            <Award size={32} aria-hidden="true"/>
          </div>

          <div className="min-w-0 flex-1">

            <h2
              id="winner-selection-heading"
              className="text-2xl font-extrabold text-[#003D24]"
            >
              {t("selection.title")}
            </h2>

            <p className="mt-3 leading-relaxed text-[#52665B]">
              {t("selection.description")}
            </p>

            <div
              className={[
                "mt-5 rounded-xl border",
                "border-[#007D36]/10",
                "bg-white p-4",
              ].join(" ")}
            >

              <p className="font-bold text-[#003D24]">
                {t("selection.importantTitle")}
              </p>

              <p className="mt-2 text-sm leading-relaxed text-[#52665B]">
                {t("selection.importantDescription")}
              </p>

            </div>

          </div>

        </div>

      </section>


      {/* =================================================
          FREQUENTLY ASKED QUESTIONS
      ================================================= */}

      <section
        aria-labelledby="contest-faq-heading"
        className={[
          "rounded-2xl border",
          "border-[#007D36]/10",
          "bg-white p-5 shadow-sm",
          "sm:p-8",
        ].join(" ")}
      >

        <div className="mb-6 flex items-start gap-3">

          <div
            className={[
              "flex h-12 w-12 shrink-0",
              "items-center justify-center",
              "rounded-xl bg-[#FFD21A]/20",
              "text-[#007D36]",
            ].join(" ")}
          >
            <CircleHelp size={25} aria-hidden="true"/>
          </div>

          <div>

            <h2
              id="contest-faq-heading"
              className="text-2xl font-extrabold text-[#003D24]"
            >
              {t("faq.title")}
            </h2>

            <p className="mt-1 leading-relaxed text-[#52665B]">
              {t("faq.description")}
            </p>

          </div>

        </div>

        <div className="space-y-3">

          {FAQ_ITEMS.map((item) => (

            <details
              key={item}
              className={[
                "group rounded-xl border",
                "border-[#007D36]/10",
                "bg-[#F3FAF6]",
              ].join(" ")}
            >

              <summary
                className={[
                  "flex cursor-pointer",
                  "list-none items-center",
                  "justify-between gap-4",
                  "rounded-xl px-4 py-4",
                  "font-semibold text-[#003D24]",
                  "transition-colors",
                  "hover:bg-[#E3F4E9]",
                  "focus-visible:outline-2",
                  "focus-visible:outline-[#007D36]",
                  "[&::-webkit-details-marker]:hidden",
                ].join(" ")}
              >

                <span>
                  {t(`faq.items.${item}.question`)}
                </span>

                <ChevronDown
                  size={20}
                  className={[
                    "shrink-0 text-[#007D36]",
                    "transition-transform",
                    "group-open:rotate-180",
                  ].join(" ")}
                  aria-hidden="true"
                />

              </summary>

              <div className="px-4 pb-5">

                <p className="text-sm leading-relaxed text-[#52665B]">
                  {t(`faq.items.${item}.answer`)}
                </p>

              </div>

            </details>

          ))}

        </div>

      </section>


      {/* =================================================
          OFFICIAL RULES NOTICE
      ================================================= */}

      <aside
        className={[
          "flex items-start gap-3",
          "rounded-xl border",
          "border-[#FFD21A]/50",
          "bg-[#FFFBE6]",
          "p-5",
        ].join(" ")}
      >

        <BookOpen
          size={22}
          className="mt-0.5 shrink-0 text-[#B58B00]"
          aria-hidden="true"
        />

        <div>

          <h2 className="font-bold text-[#003D24]">
            {t("notice.title")}
          </h2>

          <p className="mt-2 text-sm leading-relaxed text-[#52665B]">
            {t("notice.description")}
          </p>

        </div>

      </aside>


      {/* =================================================
          FINAL CALL TO ACTION
      ================================================= */}

      <section
        className={[
          "rounded-2xl",
          "bg-[#003D24]",
          "px-6 py-10",
          "text-center text-white",
          "sm:px-10 sm:py-12",
        ].join(" ")}
      >

        <div
          className={[
            "mx-auto mb-5 flex",
            "h-16 w-16 items-center",
            "justify-center rounded-2xl",
            "bg-[#FFD21A]",
            "text-[#003D24]",
          ].join(" ")}
        >
          <Gift size={30} aria-hidden="true"/>
        </div>

        <h2 className="text-2xl font-extrabold sm:text-3xl">
          {t("cta.title")}
        </h2>

        <p className="mx-auto mt-3 max-w-xl leading-relaxed text-white/80">
          {t("cta.description")}
        </p>

        <Link
          href="/contests"
          className={[
            "mt-6 inline-flex items-center",
            "justify-center gap-2",
            "rounded-xl bg-[#FFD21A]",
            "px-6 py-3.5",
            "font-bold text-[#003D24]",
            "transition-colors",
            "hover:bg-[#F5C400]",
            "focus-visible:outline-2",
            "focus-visible:outline-offset-4",
            "focus-visible:outline-white",
          ].join(" ")}
        >

          {t("actions.exploreContests")}

          <ArrowRight size={18} aria-hidden="true"/>

        </Link>

      </section>

    </div>
  );
}