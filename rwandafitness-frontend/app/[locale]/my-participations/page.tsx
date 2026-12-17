// app/[locale]/my-participations/page.tsx

import type {Metadata} from "next";

import {notFound} from "next/navigation";

import {
  getTranslations,
  setRequestLocale,
} from "next-intl/server";

import ContestNavbar from "@/features/contests/components/ContestNavbar";

import MyParticipations from "@/features/contests/components/MyParticipations";

import type {
  ContestLanguage,
} from "@/features/contests/types/contest.types";


// =========================================================
// TYPES
// =========================================================

interface MyParticipationsPageProps {
  params: Promise<{
    locale: string;
  }>;
}


// =========================================================
// LOCALE VALIDATION
// =========================================================

function isSupportedLocale(
  locale: string,
): locale is ContestLanguage {
  return locale === "en" || locale === "rw";
}


// =========================================================
// SEO METADATA
// =========================================================

export async function generateMetadata({
  params,
}: MyParticipationsPageProps): Promise<Metadata> {

  const {locale} = await params;

  if (!isSupportedLocale(locale)) {
    notFound();
  }

  const t = await getTranslations({
    locale,
    namespace: "Contests.myParticipations.metadata",
  });

  return {
    title: t("title"),

    description: t("description"),

    robots: {
      index: false,
      follow: false,
      nocache: true,

      googleBot: {
        index: false,
        follow: false,
        noarchive: true,
      },
    },
  };
}


// =========================================================
// PAGE
// =========================================================

export default async function MyParticipationsPage({
  params,
}: MyParticipationsPageProps) {

  const {locale} = await params;

  // -------------------------------------------------------
  // VALIDATE LOCALE
  // -------------------------------------------------------

  if (!isSupportedLocale(locale)) {
    notFound();
  }

  setRequestLocale(locale);


  // -------------------------------------------------------
  // RENDER
  // -------------------------------------------------------

  return (
    <main className="min-h-screen bg-[#F3FAF6] text-[#17251E]">

      {/* =================================================
          CONTEST NAVIGATION
      ================================================= */}

      <ContestNavbar />


      {/* =================================================
          PERSONAL PARTICIPATION HISTORY
      ================================================= */}

      <div
        className={[
          "mx-auto max-w-7xl",
          "px-4 py-6",
          "sm:px-6 sm:py-8",
          "lg:px-8 lg:py-10",
        ].join(" ")}
      >
        <MyParticipations />
      </div>

    </main>
  );
}