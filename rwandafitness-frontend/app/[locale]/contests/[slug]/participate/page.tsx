import type {Metadata} from "next";

import {notFound} from "next/navigation";

import {
  getTranslations,
  setRequestLocale,
} from "next-intl/server";

import ContestNavbar from "@/features/contests/components/ContestNavbar";

import ContestParticipation from "@/features/contests/components/ContestParticipation";

import type {
  ContestLanguage,
} from "@/features/contests/types/contest.types";

// =========================================================
// TYPES
// =========================================================

interface ContestParticipatePageProps {
  params: Promise<{
    locale: string;
    slug: string;
  }>;
}

// =========================================================
// LANGUAGE
// =========================================================

function getContestLanguage(
  locale: string,
): ContestLanguage {
  if (locale === "en" || locale === "rw") {
    return locale;
  }

  notFound();
}

// =========================================================
// METADATA
// =========================================================

export async function generateMetadata({
  params,
}: ContestParticipatePageProps): Promise<Metadata> {
  const {locale} = await params;

  const language = getContestLanguage(locale);

  const t = await getTranslations({
    locale: language,
    namespace: "Contests",
  });

  return {
    title: t("quiz.title"),

    description: t("quiz.description"),

    robots: {
      index: false,
      follow: false,
    },
  };
}

// =========================================================
// PAGE
// =========================================================

export default async function ContestParticipatePage({
  params,
}: ContestParticipatePageProps) {
  const {locale, slug} = await params;

  const language = getContestLanguage(locale);

  setRequestLocale(language);

  const normalizedSlug = slug.trim();

  if (!normalizedSlug) {
    notFound();
  }

  return (
    <main
      className="
        min-h-screen
        bg-[#F3FAF6]
        text-[#17251E]
      "
    >
      <ContestNavbar />

      <section
        className="
          mx-auto max-w-7xl
          px-4 py-6
          sm:px-6 sm:py-8
          lg:px-8 lg:py-10
        "
      >
        <ContestParticipation
          slug={normalizedSlug}
          language={language}
        />
      </section>
    </main>
  );
}